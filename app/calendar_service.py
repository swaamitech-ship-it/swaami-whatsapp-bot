"""Google Calendar integration via a service account.

Working hours: Monday-Friday, 09:00-13:00 IST, 30-minute slots.
The service account must be granted "Make changes to events" on the calendar.
"""
import base64
import json
import logging
from datetime import datetime, timedelta

import pytz
from google.oauth2 import service_account
from googleapiclient.discovery import build

from .config import get_settings

log = logging.getLogger("calendar")
_settings = get_settings()
_service = None

SCOPES = ["https://www.googleapis.com/auth/calendar"]


def _svc():
    global _service
    if _service is None:
        info = json.loads(base64.b64decode(_settings.google_service_account_b64))
        creds = service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
        _service = build("calendar", "v3", credentials=creds, cache_discovery=False)
    return _service


def _tz():
    return pytz.timezone(_settings.timezone)


def _candidate_slots() -> list[datetime]:
    """All slot start times in working hours over the next N days (future only)."""
    tz = _tz()
    now = datetime.now(tz)
    slots = []
    for d in range(_settings.booking_days_ahead + 1):
        day = (now + timedelta(days=d)).date()
        if day.weekday() > 4:  # 5=Sat, 6=Sun
            continue
        cursor = tz.localize(datetime.combine(
            day, datetime.min.time())).replace(hour=_settings.work_start_hour)
        end = cursor.replace(hour=_settings.work_end_hour)
        while cursor + timedelta(minutes=_settings.slot_minutes) <= end:
            if cursor > now + timedelta(hours=1):  # at least 1h notice
                slots.append(cursor)
            cursor += timedelta(minutes=_settings.slot_minutes)
    return slots


def _busy_windows(start: datetime, end: datetime) -> list[tuple[datetime, datetime]]:
    body = {
        "timeMin": start.isoformat(),
        "timeMax": end.isoformat(),
        "timeZone": _settings.timezone,
        "items": [{"id": _settings.calendar_id}],
    }
    resp = _svc().freebusy().query(body=body).execute()
    busy = resp["calendars"][_settings.calendar_id].get("busy", [])
    tz = _tz()
    out = []
    for b in busy:
        s = datetime.fromisoformat(b["start"].replace("Z", "+00:00")).astimezone(tz)
        e = datetime.fromisoformat(b["end"].replace("Z", "+00:00")).astimezone(tz)
        out.append((s, e))
    return out


def get_free_slots(max_slots: int = 8) -> list[dict]:
    """Return upcoming free slots as [{iso, label}], e.g. label='Mon 20 Jul, 09:30 AM'."""
    slots = _candidate_slots()
    if not slots:
        return []
    busy = _busy_windows(slots[0], slots[-1] + timedelta(minutes=_settings.slot_minutes))
    free = []
    for s in slots:
        e = s + timedelta(minutes=_settings.slot_minutes)
        if all(not (s < b_end and e > b_start) for b_start, b_end in busy):
            free.append({"iso": s.isoformat(), "label": s.strftime("%a %d %b, %I:%M %p")})
            if len(free) >= max_slots:
                break
    return free


def book_slot(slot_iso: str, name: str, phone: str, topic: str) -> dict:
    """Create the calendar event. Re-checks the slot is still free first."""
    tz = _tz()
    start = datetime.fromisoformat(slot_iso).astimezone(tz)
    end = start + timedelta(minutes=_settings.slot_minutes)

    # Validate: inside working hours, weekday, in the future
    if start.weekday() > 4 or not (
        _settings.work_start_hour <= start.hour < _settings.work_end_hour
    ) or start < datetime.now(tz):
        return {"ok": False, "error": "Slot is outside working hours (Mon-Fri 9 AM-1 PM IST)."}

    for b_start, b_end in _busy_windows(start, end):
        if start < b_end and end > b_start:
            return {"ok": False, "error": "That slot was just taken. Please pick another."}

    event = {
        "summary": f"WhatsApp consultation: {name}",
        "description": f"Booked via WhatsApp bot.\nName: {name}\nPhone: {phone}\nTopic: {topic}",
        "start": {"dateTime": start.isoformat(), "timeZone": _settings.timezone},
        "end": {"dateTime": end.isoformat(), "timeZone": _settings.timezone},
    }
    created = _svc().events().insert(
        calendarId=_settings.calendar_id, body=event).execute()
    return {
        "ok": True,
        "event_id": created["id"],
        "start_iso": start.isoformat(),
        "end_iso": end.isoformat(),
        "label": start.strftime("%A %d %B %Y, %I:%M %p IST"),
    }
