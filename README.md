# journal-telegram-bot
Async Telegram daily journal bot with Persian voice-to-text (BYOK Gemini), Jalali calendar, RTL PDF export, admin approval, and Docker deployment.


# Daily Journal Telegram Bot

An asynchronous, multi-user Telegram bot for daily journaling with **Persian voice-to-text transcription** (Bring Your Own Gemini API Key), **Jalali (Solar Hijri) calendar** support, **RTL Persian PDF export**, and **admin-controlled access**.

Designed to run at **zero hosting cost** using Docker (Hugging Face Spaces + Neon PostgreSQL) or locally with SQLite.

## Features

- **Text & Voice Journaling:** Send text messages or voice notes directly; voice notes are transcribed and punctuated into clean Persian using Google's `gemini-2.5-flash`.
- **BYOK (Bring Your Own Key):** Guided in-bot onboarding for users to add their own free Google AI Studio API key. Messages containing keys are immediately deleted from chat and stored encrypted.
- **Logical Day Boundary (05:00 AM):** Entries logged between `00:00` and `04:59` (Tehran time) are automatically grouped under the previous day's journal.
- **Admin-Controlled Access:** New users start in `pending` status and receive a one-time activation link (`?start=act_<token>`) to send to the admin, alongside an inline `/admin` management panel.
- **Scheduled Daily Prompts:** Fixed lightweight reminders at **07:00** (morning planning) and **21:00** (evening reflection) `Asia/Tehran`, with database fields ready for future per-user customization.
- **RTL Persian PDF Export:** Generates formatted A4 PDF journals using `Jinja2`, `WeasyPrint`, and the `Vazirmatn` font with Jalali dates and entry timestamps:
  - Last 30 days (fast & lightweight)
  - Current Jalali year
  - Previous Jalali year
- **Edit & Delete Entries:** Inline buttons under each saved entry to edit transcribed text or delete mistakes.

## Tech Stack

- **Bot Framework:** `python-telegram-bot` v21+ (Async + JobQueue)
- **Database:** `SQLAlchemy` 2.0 Async (`aiosqlite` locally, `asyncpg` for PostgreSQL/Neon)
- **Speech-to-Text:** Google GenAI SDK (`google-genai`)
- **Security:** `cryptography` (`Fernet`: AES-128-CBC + HMAC-SHA256)
- **PDF & Calendar:** `WeasyPrint`, `Jinja2`, `Vazirmatn` font, `jdatetime`
- **Deployment:** Docker (includes lightweight HTTP health-check server)

## Project Structure

```text
journal_bot/
├── app/
│   ├── main.py              # Entry point + HTTP health-check server
│   ├── config.py            # Env config & default reminder prompts
│   ├── security.py          # Fernet symmetric encryption for user API keys
│   ├── time_utils.py        # 05:00 AM logical day & Jalali date utilities
│   ├── db/
│   │   ├── database.py      # Async engine (SQLite / PostgreSQL SSL handling)
│   │   ├── models.py        # User & JournalEntry ORM models
│   │   └── crud.py          # Database operations
│   ├── services/
│   │   ├── gemini_stt.py    # Gemini key validation & voice transcription
│   │   ├── pdf_generator.py # Async-safe WeasyPrint RTL PDF rendering
│   │   └── scheduler.py     # Daily 07:00 & 21:00 Tehran reminder jobs
│   ├── handlers/
│   │   ├── start_auth.py    # Registration, activation links, /cancel
│   │   ├── onboarding.py    # AI Studio guide & /set_key flow
│   │   ├── journal.py       # Text/voice handlers, edit/delete, /today
│   │   ├── export.py        # /export menu & cooldown protection
│   │   └── admin.py         # /admin panel (approve/ban users)
│   └── templates/
│       └── journal.html     # RTL A4 PDF layout template
├── Dockerfile
├── requirements.txt
└── .env.example
```

## Quick Start (Local)

### 1. Clone & Configure Environment
```bash
git clone [https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git](https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git)
cd YOUR_REPO_NAME
cp .env.example .env
```

Generate an encryption key for `ENCRYPTION_KEY`:
```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Fill in `.env`:
```env
BOT_TOKEN=your_telegram_bot_token
ADMIN_ID=your_numeric_telegram_id
ENCRYPTION_KEY=generated_fernet_key
DATABASE_URL=sqlite+aiosqlite:///./journal.db
GEMINI_MODEL=gemini-2.5-flash
PORT=7860
```

### 2. Run with Docker (Recommended)
Docker automatically installs `WeasyPrint` system dependencies and downloads the `Vazirmatn` font:
```bash
docker build -t journal-bot .
docker run --env-file .env -v "${PWD}/journal.db:/app/journal.db" journal-bot
```

## Free Cloud Deployment (Hugging Face Spaces + Neon)

1. Create a free PostgreSQL database on [Neon](https://neon.tech) and copy its connection string.
2. Create a **Private Docker Space** on [Hugging Face Spaces](https://huggingface.co/spaces) and push this repository.
3. Add `BOT_TOKEN`, `ADMIN_ID`, `ENCRYPTION_KEY`, and `DATABASE_URL` (Neon URL) under **Settings → Variables and secrets**.
4. *(Optional)* Add a free ping every 12 hours on [cron-job.org](https://cron-job.org) pointing to your Space's root URL to keep the container awake 24/7.

## Bot Commands

| Command | Description |
|---|---|
| `/start` | Register, check status, or view help |
| `/today` | Show all entries for the current logical day |
| `/export` | Generate PDF (Last 30 days / Current year / Previous year) |
| `/set_key` | Add or update personal Google AI Studio API key |
| `/cancel` | Cancel current edit or key-entry state |
| `/admin` | Manage pending, active, and banned users (Admin only) |

## License

MIT
