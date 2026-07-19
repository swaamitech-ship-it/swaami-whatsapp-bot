"""FastAPI app: receives Meta webhooks, replies via the agent.

Meta requires a fast 200 response, so message processing happens in a
background task after we acknowledge the webhook.
"""
import logging

from fastapi import BackgroundTasks, FastAPI, Query, Request, Response

from . import agent, db, whatsapp
from .config import get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("main")
settings = get_settings()

app = FastAPI(title="SWAAMI TECH WhatsApp Bot", docs_url=None, redoc_url=None)


@app.get("/")
async def health():
    return {"status": "ok", "service": "swaami-whatsapp-bot"}


@app.get("/webhook")
async def verify_webhook(
    mode: str = Query("", alias="hub.mode"),
    token: str = Query("", alias="hub.verify_token"),
    challenge: str = Query("", alias="hub.challenge"),
):
    """Meta's one-time webhook verification handshake."""
    if mode == "subscribe" and token == settings.wa_verify_token:
        return Response(content=challenge, media_type="text/plain")
    return Response(status_code=403)


async def _handle_message(wa_id: str, message_id: str, text: str) -> None:
    try:
        await whatsapp.mark_read(message_id)
        answer = await agent.reply(wa_id, text)
        await whatsapp.send_text(wa_id, answer)
    except Exception:
        log.exception("Failed handling message %s", message_id)


@app.post("/webhook")
async def receive_webhook(request: Request, background: BackgroundTasks):
    try:
        payload = await request.json()
    except Exception:
        return {"status": "ignored"}

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for status in value.get("statuses", []):
                log.info("Delivery status: %s -> %s | errors: %s",
                         status.get("recipient_id"), status.get("status"),
                         status.get("errors"))
            for msg in value.get("messages", []):
                message_id = msg.get("id", "")
                wa_id = msg.get("from", "")
                if not message_id or not wa_id:
                    continue
                if db.already_processed(message_id):
                    continue  # Meta retried an already-handled webhook

                msg_type = msg.get("type")
                if msg_type == "text":
                    text = msg.get("text", {}).get("body", "").strip()
                elif msg_type == "interactive":
                    inter = msg.get("interactive", {})
                    text = (inter.get("button_reply") or inter.get("list_reply")
                            or {}).get("title", "")
                elif msg_type == "button":
                    text = msg.get("button", {}).get("text", "")
                else:
                    background.add_task(
                        whatsapp.send_text, wa_id,
                        "I can only read text messages for now 🙏 Please type your "
                        "question. / कृपया अपना प्रश्न टाइप करें. / कृपया तुमचा प्रश्न टाइप करा.")
                    continue

                if text:
                    background.add_task(_handle_message, wa_id, message_id, text)

    return {"status": "ok"}
