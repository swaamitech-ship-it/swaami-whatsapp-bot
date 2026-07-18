"""Send messages via the Meta WhatsApp Cloud API."""
import logging

import httpx

from .config import get_settings

log = logging.getLogger("whatsapp")
_settings = get_settings()

BASE = f"https://graph.facebook.com/{_settings.graph_api_version}"


async def _post(payload: dict) -> None:
    url = f"{BASE}/{_settings.wa_phone_number_id}/messages"
    headers = {"Authorization": f"Bearer {_settings.wa_access_token}"}
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(url, json=payload, headers=headers)
        if r.status_code >= 400:
            log.error("WhatsApp send failed %s: %s", r.status_code, r.text)


async def send_text(to: str, body: str) -> None:
    """WhatsApp limits a text body to 4096 chars; split long replies."""
    for i in range(0, len(body), 3900):
        await _post({
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": body[i:i + 3900], "preview_url": False},
        })


async def mark_read(message_id: str) -> None:
    await _post({
        "messaging_product": "whatsapp",
        "status": "read",
        "message_id": message_id,
    })


async def notify_admin(text: str) -> None:
    """Best-effort alert to the business owner's WhatsApp.

    Note: this free-form message is only delivered if the admin number has
    messaged the bot within the last 24 hours (Meta's service window rule).
    Leads are always saved in Supabase regardless.
    """
    if not _settings.admin_wa_number:
        return
    try:
        await send_text(_settings.admin_wa_number, text)
    except Exception as e:  # never let an alert failure break the user flow
        log.warning("Admin notify failed: %s", e)
