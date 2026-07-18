"""Supabase data layer: chat sessions, leads, appointments, message dedupe, RAG search."""
import logging
from datetime import datetime, timezone

from supabase import create_client, Client

from .config import get_settings

log = logging.getLogger("db")
_settings = get_settings()
_client: Client | None = None

MAX_HISTORY_TURNS = 20  # keep the last N messages per user


def sb() -> Client:
    global _client
    if _client is None:
        _client = create_client(_settings.supabase_url, _settings.supabase_service_key)
    return _client


# ---------- message dedupe (Meta retries webhooks) ----------

def already_processed(message_id: str) -> bool:
    try:
        res = sb().table("processed_messages").select("message_id").eq(
            "message_id", message_id).execute()
        if res.data:
            return True
        sb().table("processed_messages").insert({"message_id": message_id}).execute()
        return False
    except Exception:
        # A unique-key violation on insert also means "already processed"
        return True


# ---------- chat history ----------

def get_history(wa_id: str) -> list[dict]:
    res = sb().table("sessions").select("history").eq("wa_id", wa_id).execute()
    if res.data:
        return res.data[0].get("history") or []
    return []


def save_history(wa_id: str, history: list[dict]) -> None:
    history = history[-MAX_HISTORY_TURNS:]
    sb().table("sessions").upsert({
        "wa_id": wa_id,
        "history": history,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }).execute()


# ---------- leads (quote requests) ----------

def save_lead(wa_id: str, name: str, requirements: str, language: str) -> int:
    res = sb().table("leads").insert({
        "wa_id": wa_id,
        "name": name,
        "requirements": requirements,
        "language": language,
        "status": "new",
    }).execute()
    return res.data[0]["id"]


# ---------- appointments ----------

def save_appointment(wa_id: str, name: str, topic: str,
                     start_iso: str, end_iso: str, event_id: str) -> None:
    sb().table("appointments").insert({
        "wa_id": wa_id,
        "name": name,
        "topic": topic,
        "start_ts": start_iso,
        "end_ts": end_iso,
        "event_id": event_id,
    }).execute()


# ---------- RAG vector search ----------

def match_documents(query_embedding: list[float], top_k: int = 5) -> list[dict]:
    res = sb().rpc("match_documents", {
        "query_embedding": query_embedding,
        "match_count": top_k,
    }).execute()
    return res.data or []
