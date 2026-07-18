# SWAAMI TECH — WhatsApp AI Assistant

A production-grade WhatsApp chatbot for www.swaamitech.com that:

- answers questions **from your website content** (RAG — no hallucinated answers)
- chats in **English, Hindi, and Marathi** automatically
- collects **quote requirements** and saves them as leads (you quote manually)
- **books 30-min consultations** on your Google Calendar (Mon–Fri, 9 AM–1 PM IST)
- alerts you on WhatsApp when a lead or booking comes in

Everything runs on free tiers: Meta WhatsApp Cloud API, Google Gemini, Supabase, Google Calendar, and Render hosting. Incoming customer conversations on WhatsApp are free and unlimited, so day-to-day running cost is ₹0.

---

## Architecture

```
Customer on WhatsApp
        │
        ▼
Meta WhatsApp Cloud API ──webhook──► FastAPI app (Render, free)
                                         │
                     ┌───────────────────┼──────────────────────┐
                     ▼                   ▼                      ▼
              Gemini 2.5 Flash     Supabase (free)        Google Calendar
              (chat + embeddings)  • vector KB (pgvector) (availability +
                                   • chat history          booking)
                                   • leads & appointments
```

---

## Part 1 — Supabase (database + vector store) — 10 min

1. Go to https://supabase.com → sign up free → **New project** (choose a region near India, e.g. Mumbai).
2. Once created, open **SQL Editor** → paste the entire contents of `sql/schema.sql` → **Run**. You should see "Success".
3. Go to **Project Settings → API** and copy:
   - **Project URL** → this is `SUPABASE_URL`
   - **service_role key** (under "Project API keys") → this is `SUPABASE_SERVICE_KEY`. Keep it secret — it is server-side only.

## Part 2 — Google Gemini API key — 2 min

1. Go to https://aistudio.google.com → sign in → **Get API key** → **Create API key**.
2. Copy it → this is `GEMINI_API_KEY`. The free tier is more than enough for under 50 chats/day.

## Part 3 — Google Calendar service account — 10 min

1. Go to https://console.cloud.google.com → create a project (e.g. `swaami-bot`).
2. In the search bar, find **Google Calendar API** → **Enable**.
3. Go to **IAM & Admin → Service Accounts → Create Service Account** (name: `whatsapp-bot`) → Create → skip the optional steps → Done.
4. Click the new service account → **Keys → Add key → Create new key → JSON** → a JSON file downloads.
5. Copy the service account's **email** (looks like `whatsapp-bot@swaami-bot.iam.gserviceaccount.com`).
6. Open https://calendar.google.com → hover your calendar → **Settings and sharing** → **Share with specific people** → add the service-account email with permission **"Make changes to events"**.
7. In the same settings page, copy the **Calendar ID** (usually your Gmail address) → this is `CALENDAR_ID`.
8. Convert the JSON key to base64 (one line):
   - Linux/Mac: `base64 -w0 service-account.json`
   - Windows PowerShell: `[Convert]::ToBase64String([IO.File]::ReadAllBytes("service-account.json"))`
   - Result → `GOOGLE_SERVICE_ACCOUNT_B64`

## Part 4 — Meta WhatsApp Cloud API — 20 min

You need: a Facebook account, and a phone number **not already registered on WhatsApp** (a fresh SIM works; you can also delete WhatsApp from an old number first).

1. Go to https://developers.facebook.com → **My Apps → Create App** → type **Business** → name it (e.g. "Swaami Bot").
2. On the app dashboard, find **WhatsApp** → **Set up**. Meta creates a test number for you and asks you to link/create a **Meta Business Portfolio**.
3. Open **WhatsApp → API Setup**. Note the **Phone number ID** → this is `WA_PHONE_NUMBER_ID`.
   - For testing you can use Meta's free **test number** and add up to 5 recipient numbers.
   - For production, click **Add phone number** and register your business number (free; requires SMS/voice OTP).
4. **Permanent access token** (the token on the API Setup page expires in 24 h — don't use it in production):
   1. Go to https://business.facebook.com → **Settings → Business settings → Users → System users** → **Add** → name `bot-server`, role **Admin**.
   2. **Add Assets** → select your app → toggle **Manage app** → Save.
   3. **Generate new token** → choose your app → token expiration **Never** → tick permissions `whatsapp_business_messaging` and `whatsapp_business_management` → Generate.
   4. Copy the token → this is `WA_ACCESS_TOKEN`.
5. Choose any secret string as `WA_VERIFY_TOKEN` (e.g. `swaami-verify-2026`). You'll enter the same value in the webhook form in Part 6.

## Part 5 — Ingest your website (build the knowledge base) — 5 min

On your own computer (needs Python 3.11+):

```bash
cd swaami-whatsapp-bot
python -m venv venv
# Windows: venv\Scripts\activate     Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env      # Mac/Linux: cp .env.example .env
# open .env and fill in all values from Parts 1-4
python -m ingest.ingest_website
```

You should see each page fetched and "N chunks stored". Re-run this any time the website changes. You can also feed extra text/markdown files (FAQs, brochures, case studies):

```bash
python -m ingest.ingest_website faqs.txt services-details.md
```

## Part 6 — Deploy on Render (free) — 10 min

1. Push this folder to a **private GitHub repo** (never commit `.env` or the JSON key).
2. Go to https://render.com → sign up → **New → Web Service** → connect the repo.
3. Render reads `render.yaml` automatically (free plan, `uvicorn` start command). Before deploying, open the **Environment** tab and add every variable from your `.env`.
4. Deploy. When live, note your URL, e.g. `https://swaami-whatsapp-bot.onrender.com`. Visiting it should show `{"status":"ok"}`.
5. **Connect the webhook**: in your Meta app → **WhatsApp → Configuration** → **Webhook → Edit**:
   - Callback URL: `https://YOUR-APP.onrender.com/webhook`
   - Verify token: the exact `WA_VERIFY_TOKEN` value
   - Click **Verify and save**, then under **Webhook fields** click **Manage** and **Subscribe** to `messages`.
6. **Keep it awake**: Render's free tier sleeps after 15 min idle (first message after sleep is slow). Fix: create a free monitor at https://uptimerobot.com that pings `https://YOUR-APP.onrender.com/` every 10 minutes.

## Part 7 — Test it

1. From your phone, send "Hi" to the bot's WhatsApp number (if using Meta's test number, add your phone as a recipient on the API Setup page first).
2. Try, in any language:
   - "What services do you provide?" / "तुम्ही कोणत्या सेवा देता?"
   - "I want a quote for a mobile app with AI features"
   - "Book an appointment" → it will list free slots and book on your calendar.
3. Message the bot once **from your admin number** (`ADMIN_WA_NUMBER`) — after that, lead and booking alerts can reach you (WhatsApp only allows free-form messages within a 24-h window after the recipient last messaged; alerts are always saved in Supabase regardless — check the `leads` and `appointments` tables).

## Going live checklist

- [ ] Registered your real business number in Meta (not the test number)
- [ ] Set the display name and business profile in **WhatsApp Manager**
- [ ] App switched from **Development** to **Live** mode (Meta app dashboard, top bar). For messaging your own customers who initiate chats, no App Review is needed for `whatsapp_business_messaging` when using your own number via a System User token
- [ ] `.env` values set in Render, not in code
- [ ] UptimeRobot ping active
- [ ] Website re-ingested after any content change

## Costs & limits (as of mid-2026)

| Component | Free allowance | Enough for you? |
|---|---|---|
| WhatsApp Cloud API | Customer-initiated (service) conversations: free & unlimited | Yes — the bot only replies |
| Gemini 2.5 Flash free tier | ~hundreds of requests/day | Yes at <50 chats/day |
| Supabase free | 500 MB DB, 2 free projects | Yes |
| Render free | 750 hrs/month web service | Yes |
| Google Calendar API | 1M queries/day | Yes |

The only future cost is if you start sending **outbound template messages** (marketing/utility) — those are billed per message by Meta.

## Maintenance & troubleshooting

- **Bot doesn't reply**: check Render → Logs. Common causes: wrong `WA_ACCESS_TOKEN` (401 in logs), webhook not subscribed to `messages`, or app asleep (add UptimeRobot).
- **"Search unavailable"** answers: Supabase keys wrong, or ingestion never ran.
- **Booking fails**: calendar not shared with the service-account email, or `CALENDAR_ID` wrong.
- **Change working hours / slot length**: edit `WORK_START_HOUR`, `WORK_END_HOUR`, `SLOT_MINUTES` env vars (see `app/config.py`) — no code changes needed.
- **View leads**: Supabase → Table Editor → `leads`. Update `status` to `quoted`/`closed` as you process them.
- **Reset a stuck conversation**: delete that user's row in the `sessions` table.

## Security notes

- The `service_role` Supabase key and the Meta token must exist **only** as environment variables on the server.
- The webhook endpoint ignores malformed payloads and deduplicates Meta's retries via the `processed_messages` table.
- The system prompt forbids the model from inventing prices or revealing internals; quotes are always human-made.
