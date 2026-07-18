"""Ingest swaamitech.com into the Supabase vector store.

Run locally whenever the website (or extra docs) change:

    python -m ingest.ingest_website                # crawl the website
    python -m ingest.ingest_website extra.txt ...  # also ingest local .txt/.md files

Pipeline: fetch pages -> strip HTML -> chunk (~1200 chars, 200 overlap)
-> embed with gemini-embedding-001 (768 dims) -> replace rows in Supabase.
"""
import sys
import time

import requests
from bs4 import BeautifulSoup
from google import genai
from google.genai import types

from app.config import get_settings
from app.db import sb

settings = get_settings()
client = genai.Client(api_key=settings.gemini_api_key)

PAGES = [
    "https://www.swaamitech.com/index.html",
    "https://www.swaamitech.com/services.html",
    "https://www.swaamitech.com/about.html",
    "https://www.swaamitech.com/contact.html",
]

CHUNK_SIZE = 1200
CHUNK_OVERLAP = 200


def fetch_text(url: str) -> str:
    r = requests.get(url, timeout=30, headers={"User-Agent": "SwaamiBot-Ingest/1.0"})
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [ln.strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def chunk_text(text: str) -> list[str]:
    chunks, start = [], 0
    while start < len(text):
        end = start + CHUNK_SIZE
        if end < len(text):
            # try to break on a newline or sentence end for cleaner chunks
            window = text[start:end]
            cut = max(window.rfind("\n"), window.rfind(". "))
            if cut > CHUNK_SIZE // 2:
                end = start + cut + 1
        chunks.append(text[start:end].strip())
        start = max(end - CHUNK_OVERLAP, start + 1)
    return [c for c in chunks if len(c) > 80]


def embed(texts: list[str]) -> list[list[float]]:
    out = []
    for i in range(0, len(texts), 20):  # batch; stay well under free-tier limits
        batch = texts[i:i + 20]
        resp = client.models.embed_content(
            model=settings.gemini_embed_model,
            contents=batch,
            config=types.EmbedContentConfig(
                task_type="RETRIEVAL_DOCUMENT",
                output_dimensionality=settings.embed_dimensions,
            ),
        )
        out.extend([list(e.values) for e in resp.embeddings])
        time.sleep(1)
    return out


def ingest_source(url: str, text: str) -> int:
    chunks = chunk_text(text)
    if not chunks:
        print(f"  !! no usable text in {url}")
        return 0
    vectors = embed(chunks)
    sb().table("documents").delete().eq("url", url).execute()
    rows = [{"url": url, "chunk": c, "embedding": v} for c, v in zip(chunks, vectors)]
    for i in range(0, len(rows), 50):
        sb().table("documents").insert(rows[i:i + 50]).execute()
    return len(rows)


def main():
    total = 0
    for url in PAGES:
        print(f"Fetching {url} ...")
        try:
            text = fetch_text(url)
        except Exception as e:
            print(f"  !! failed: {e}")
            continue
        n = ingest_source(url, text)
        print(f"  -> {n} chunks stored")
        total += n

    # Optional local files passed as arguments (product sheets, FAQs, etc.)
    for path in sys.argv[1:]:
        print(f"Ingesting file {path} ...")
        with open(path, encoding="utf-8") as f:
            n = ingest_source(f"file://{path}", f.read())
        print(f"  -> {n} chunks stored")
        total += n

    print(f"\nDone. {total} chunks in the knowledge base.")


if __name__ == "__main__":
    main()
