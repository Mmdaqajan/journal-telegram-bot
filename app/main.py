import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import BotCommand
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)
from app.config import BOT_TOKEN, PORT, validate_config
from app.db.database import init_db
from app.handlers.admin import admin_callback, admin_command
from app.handlers.export import export_callback, export_command
from app.handlers.journal import (
    entry_action_callback,
    handle_text_message,
    handle_voice_message,
    today_command,
)
from app.handlers.onboarding import set_key_command, start_set_key_callback
from app.handlers.start_auth import cancel_command, start_command
from app.services.scheduler import setup_scheduler

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


class _HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, format, *args):
        return  # جلوگیری از شلوغ شدن لاگ‌ها با پینگ‌های health check


def start_health_server() -> None:
    """وب‌سرور سبک برای زنده ماندن در Hugging Face Spaces و پینگ cron-job.org"""
    server = HTTPServer(("0.0.0.0", PORT), _HealthHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    logger.info("Health check server listening on port %s", PORT)


async def post_init(app: Application) -> None:
    await init_db()
    await app.bot.set_my_commands(
        [
            BotCommand("start", "شروع و راهنما"),
            BotCommand("today", "مشاهده ژورنال امروز"),
            BotCommand("export", "دریافت خروجی PDF"),
            BotCommand("set_key", "تنظیم یا تغییر کلید Gemini"),
            BotCommand("cancel", "لغو عملیات فعلی"),
        ]
    )
    logger.info("Database initialized and bot commands registered.")


def main() -> None:
    validate_config()
    start_health_server()

    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()

    # دستورات
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("cancel", cancel_command))
    app.add_handler(CommandHandler("set_key", set_key_command))
    app.add_handler(CommandHandler("today", today_command))
    app.add_handler(CommandHandler("export", export_command))
    app.add_handler(CommandHandler("admin", admin_command))

    # دکمه‌های شیشه‌ای
    app.add_handler(CallbackQueryHandler(start_set_key_callback, pattern=r"^start_set_key$"))
    app.add_handler(CallbackQueryHandler(entry_action_callback, pattern=r"^entry_(edit|del):\d+$"))
    app.add_handler(CallbackQueryHandler(export_callback, pattern=r"^exp:"))
    app.add_handler(CallbackQueryHandler(admin_callback, pattern=r"^adm:"))

    # پیام‌های متنی و صوتی
    app.add_handler(MessageHandler(filters.VOICE, handle_voice_message))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message))

    # یادآورهای روزانه ۰۷:۰۰ و ۲۱:۰۰ تهران
    setup_scheduler(app)

    logger.info("Journal bot started.")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()