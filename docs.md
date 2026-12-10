# Technical Documentation — Daily Journal Telegram Bot

## 1. Architecture Overview

The bot is an asynchronous Python application structured into four layers:

- **Handlers (`app/handlers/`)**: Telegram update routing, authorization checks, inline button callbacks, and user state handling (`context.user_data`).
- **Services (`app/services/`)**: External integrations and CPU-bound tasks (Gemini STT, WeasyPrint PDF rendering, daily reminder scheduler).
- **Database (`app/db/`)**: Async SQLAlchemy 2.0 ORM supporting both local SQLite (`aiosqlite`) and production PostgreSQL (`asyncpg`, e.g., Neon).
- **Core Utilities (`app/`)**: Environment config, Fernet symmetric encryption, Jalali/logical-day time logic, and a lightweight HTTP health-check server.

```text
Telegram User
   │
   ▼
python-telegram-bot (Async Polling)
   ├── start_auth.py / admin.py   ──► User approval (pending -> active/banned)
   ├── onboarding.py              ──► BYOK Gemini API key (Fernet encrypted)
   ├── journal.py                 ──► Text & Voice (Gemini STT in thread)
   ├── export.py                  ──► Jinja2 + WeasyPrint PDF (in thread)
   └── scheduler.py               ──► Daily 07:00 & 21:00 Asia/Tehran jobs
   │
   ▼
SQLAlchemy Async Engine (SQLite local / Neon PostgreSQL cloud)
```

---

## 2. Core Business Rules

### Logical Day Boundary (05:00 AM Tehran)
- A journal day starts at **05:00 AM (`Asia/Tehran`)**.
- Any entry logged between `00:00` and `04:59` is stored with `journal_date` set to the **previous calendar day**, while `created_at` preserves the exact submission timestamp.
- All timestamps are stored as naive `Asia/Tehran` datetimes for uniform behavior across SQLite and PostgreSQL.

### Access Control & Onboarding
1. New users start as `pending` with a unique `activation_token`.
2. Users send `https://t.me/<bot_username>?start=act_<token>` to the admin (`ADMIN_ID`).
3. Admin clicks the link (or uses `/admin`) → status switches to `active`, `activation_token` is cleared, and the bot sends the Google AI Studio onboarding guide.
4. Text journaling works immediately; voice journaling requires a valid personal Gemini API key (`/set_key`).

### Security (BYOK API Keys)
- Messages containing user API keys are deleted from chat immediately upon receipt.
- Keys are validated against Gemini API, encrypted with `cryptography.fernet.Fernet` (`AES-128-CBC` + `HMAC-SHA256`), and stored in `users.encrypted_api_key`.
- Changing `ENCRYPTION_KEY` invalidates previously stored keys (users must re-submit via `/set_key`).

### PDF Export & Rate Limiting
- Export options: **Last 30 days**, **Current Jalali year**, and **Previous Jalali year**.
- Rendered via `Jinja2` (`app/templates/journal.html`) + `WeasyPrint` + `Vazirmatn` font inside `asyncio.to_thread` so the event loop stays responsive.
- **Admin (`ADMIN_ID`)**: Unlimited exports.
- **Standard users**: Cooldown enforced via `YEARLY_EXPORT_COOLDOWN_SECONDS` (default: `7200` seconds / 2 hours), recorded only after successful PDF delivery.

---

## 3. Database Schema

### `users`
| Column | Type | Notes |
|---|---|---|
| `telegram_id` | `BigInteger` (PK) | Telegram numeric user ID |
| `username` | `String(128)` | Nullable |
| `full_name` | `String(256)` | Synced on `/start` |
| `status` | `String(20)` | Indexed: `pending`, `active`, `banned` |
| `activation_token` | `String(64)` | Unique, nullable; cleared after activation |
| `encrypted_api_key` | `Text` | Nullable; Fernet-encrypted Gemini key |
| `morning_prompt` | `Text` | Nullable; falls back to `DEFAULT_MORNING_PROMPT` |
| `night_prompt` | `Text` | Nullable; falls back to `DEFAULT_NIGHT_PROMPT` |
| `created_at` | `DateTime` | Tehran naive timestamp |

### `journal_entries`
| Column | Type | Notes |
|---|---|---|
| `id` | `Integer` (PK) | Auto-increment |
| `user_id` | `BigInteger` (FK) | References `users.telegram_id` (`CASCADE`) |
| `journal_date` | `Date` | Logical day date (05:00 boundary) |
| `jalali_year` | `Integer` | Precomputed Solar Hijri year (e.g., `1405`) for fast yearly queries |
| `created_at` | `DateTime` | Exact entry time (Tehran naive) |
| `input_type` | `String(16)` | `text` or `voice` |
| `content` | `Text` | Saved journal text |

**Indexes:**
- `ix_entries_user_date (user_id, journal_date)`
- `ix_entries_user_jyear (user_id, jalali_year)`

---

## 4. Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `BOT_TOKEN` | Yes | — | Telegram bot token from `@BotFather` |
| `ADMIN_ID` | Yes | — | Admin's numeric Telegram ID |
| `ENCRYPTION_KEY` | Yes | — | 44-char Fernet key |
| `DATABASE_URL` | No | `sqlite+aiosqlite:///./journal.db` | SQLite path (local) or PostgreSQL URL (cloud) |
| `GEMINI_MODEL` | No | `gemini-3.8-flash` | Gemini model ID used for Persian voice STT |
| `PORT` | No | `7860` | HTTP health-check server port |

---

## 5. Deployment

### Option A: Zero-Cost Cloud (Hugging Face Spaces + Neon)
1. **Neon PostgreSQL**: Create a free database at `neon.tech` and copy the `postgresql://...` connection string (`database.py` automatically converts it to `postgresql+asyncpg://` and handles SSL).
2. **Hugging Face Space**: Create a **Private** Space with **Docker (Blank)** SDK and push this repository.
3. **Secrets**: Under Space *Settings → Variables and secrets*, set `BOT_TOKEN`, `ADMIN_ID`, `ENCRYPTION_KEY`, `DATABASE_URL`, and `GEMINI_MODEL`.
4. **Keep-Alive**: Add a free HTTP GET monitor on `cron-job.org` every 12 hours targeting `https://<user>-<space>.hf.space/` (returns `200 OK`).

### Option B: Linux VPS with Docker
```bash
git clone <repo_url> && cd journal-telegram-bot
cp .env.example .env && nano .env
mkdir -p data
docker build -t journal-bot .
docker run -d --name journal-bot --restart unless-stopped \
  --env-file .env -v "$(pwd)/data:/app/data" journal-bot
```