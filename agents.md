# AGENTS.md — AI Coding Agent Instructions

This repository contains an asynchronous Persian daily journal Telegram bot built with Python, `python-telegram-bot`, SQLAlchemy Async, Google GenAI (`google-genai`), and WeasyPrint.

## Repository Map

- `app/main.py`: Application bootstrap, handler registration, `BotCommand` setup, and background HTTP health-check server (`PORT`, default `7860`).
- `app/config.py`: Env loading, constants (`DAY_START_HOUR = 5`, `YEARLY_EXPORT_COOLDOWN_SECONDS = 7200`), and default reminder prompts.
- `app/security.py`: `Fernet` encrypt/decrypt helpers for user Gemini API keys.
- `app/time_utils.py`: `Asia/Tehran` naive datetimes, 05:00 AM logical day calculation, Jalali formatting, and Persian digit conversion.
- `app/db/`: `database.py` (engine + Neon/Postgres SSL URL normalization), `models.py` (`User`, `JournalEntry`), `crud.py` (all DB queries).
- `app/services/`: `gemini_stt.py` (key check + audio transcription), `pdf_generator.py` (Jinja2 + WeasyPrint), `scheduler.py` (07:00 & 21:00 daily jobs).
- `app/handlers/`: `start_auth.py`, `onboarding.py`, `journal.py`, `export.py`, `admin.py`.
- `app/templates/journal.html`: RTL A4 HTML/CSS template expecting `Vazirmatn-Regular.ttf` and `Vazirmatn-Bold.ttf` under `app/templates/fonts/` (fetched automatically during Docker build).

## Build & Run Commands

Local Docker build/run (Windows PowerShell):
```powershell
$env:DOCKER_BUILDKIT="0"
docker build -t journal-bot .
docker run --rm --env-file .env -v "${PWD}/data:/app/data" journal-bot
```

Inspect available Gemini Flash models on a key:
```powershell
docker run --rm journal-bot python -c "from google import genai; c = genai.Client(api_key='KEY'); print('\n'.join(m.name for m in c.models.list() if 'flash' in m.name.lower()))"
```

## Non-Negotiable Coding Conventions

1. **Always use `parse_mode="HTML"` in Telegram messages** (never legacy `"Markdown"`). Escape all dynamic strings (`full_name`, `username`, URLs, entry text) with `html.escape(...)` to prevent `BadRequest: Can't parse entities` errors caused by underscores or symbols.
2. **Never block the asyncio event loop**: Wrap synchronous SDK/CPU calls (`genai.Client`, `weasyprint.HTML(...).write_pdf()`) in `asyncio.to_thread(...)`.
3. **Never persist or log plaintext user API keys**: Always delete the user's Telegram message containing the key, encrypt via `app.security.encrypt_api_key`, and never log raw tokens/keys.
4. **Preserve time invariants**:
   - Use `now_tehran_naive()` and `get_logical_date(dt)` from `app/time_utils.py` for all entries and date queries.
   - Always compute and store `jalali_year` alongside `journal_date` so yearly exports stay indexed and fast.
5. **Keep database compatibility dual-mode**: Every SQLAlchemy model and query must work on both `sqlite+aiosqlite` (local) and `postgresql+asyncpg` (Neon/production). Do not introduce SQLite-only or Postgres-only raw SQL without guarding.
6. **Keep schema lightweight**: `users.morning_prompt` and `users.night_prompt` must remain nullable (`None` falls back to constants in `app/config.py`).

## Known Pitfalls & Fixed Issues

- **SQLAlchemy Async dependency**: `requirements.txt` must keep `SQLAlchemy[asyncio]>=2.0.35` so `greenlet` is installed.
- **Neon / `asyncpg` SSL**: `app/db/database.py` strips `sslmode` and `channel_binding` from `DATABASE_URL` and passes `connect_args={"ssl": "require"}` instead, because `asyncpg` rejects `sslmode` as a query param.
- **Telegram voice MIME types**: Strip codec suffixes (e.g., `audio/ogg; codecs=opus` → `audio/ogg`) before sending audio bytes to Gemini.
- **Model lifecycle**: `gemini-2.5-flash` is deprecated; default to `gemini-3.8-flash` (override via `GEMINI_MODEL` env var).
- **Export cooldown**: Admin (`ADMIN_ID`) bypasses the 2-hour cooldown; for non-admin users, record the cooldown timestamp only after PDF delivery succeeds (never on empty results or errors).
- **`.env` parsing with Docker**: Do not wrap `.env` values in quotes or add inline `#` comments, as `docker run --env-file` passes them literally.

## Before Editing / Committing

- Ensure `.env`, `data/`, and `*.db` remain gitignored.
- After modifying any Python file or template, rebuild the Docker image before testing.
- Keep all user-facing bot texts in natural Persian; keep code, logs, and technical docs in English.