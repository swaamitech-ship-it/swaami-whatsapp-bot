"""Central configuration. Every value comes from environment variables (.env)."""
import os
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ---- WhatsApp Cloud API (Meta) ----
    wa_access_token: str = ""          # Permanent System User token
    wa_phone_number_id: str = ""       # From Meta App > WhatsApp > API Setup
    wa_verify_token: str = "swaami-verify-2026"  # You choose this; must match Meta webhook config
    graph_api_version: str = "v21.0"

    # ---- Google Gemini (free tier) ----
    gemini_api_key: str = ""
    gemini_chat_model: str = "gemini-2.5-flash"
    gemini_embed_model: str = "gemini-embedding-001"
    embed_dimensions: int = 768

    # ---- Supabase (free tier) ----
    supabase_url: str = ""
    supabase_service_key: str = ""     # service_role key (server-side only!)

    # ---- Google Calendar ----
    google_service_account_b64: str = ""  # base64 of the service-account JSON
    calendar_id: str = ""                 # e.g. yourname@gmail.com
    timezone: str = "Asia/Kolkata"
    slot_minutes: int = 30
    booking_days_ahead: int = 14
    # Working hours: Mon-Fri (0-4), 09:00-13:00
    work_start_hour: int = 9
    work_end_hour: int = 13

    # ---- Business ----
    business_name: str = "SWAAMI TECH"
    business_email: str = "info@swaamitech.com"
    admin_wa_number: str = ""          # e.g. 9198XXXXXXXX (gets lead/booking alerts)

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()
