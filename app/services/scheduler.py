import asyncio
import logging
from datetime import time
from telegram.error import Forbidden, TelegramError
from telegram.ext import Application, ContextTypes
from app.config import DEFAULT_MORNING_PROMPT, DEFAULT_NIGHT_PROMPT, TEHRAN_TZ
from app.db.crud import get_users_by_status

logger = logging.getLogger(__name__)


async def _send_broadcast_reminder(context: ContextTypes.DEFAULT_TYPE, period: str) -> None:
    users = await get_users_by_status("active")
    if not users:
        return

    for user in users:
        if period == "morning":
            text = user.morning_prompt or DEFAULT_MORNING_PROMPT
        else:
            text = user.night_prompt or DEFAULT_NIGHT_PROMPT

        try:
            await context.bot.send_message(chat_id=user.telegram_id, text=text)
            await asyncio.sleep(0.05)  # رعایت Rate Limit تلگرام
        except Forbidden:
            logger.info("کاربر %s ربات را بلاک کرده است.", user.telegram_id)
        except TelegramError as exc:
            logger.warning("خطا در ارسال یادآور به %s: %s", user.telegram_id, exc)


async def morning_reminder_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    await _send_broadcast_reminder(context, "morning")


async def night_reminder_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    await _send_broadcast_reminder(context, "night")


def setup_scheduler(app: Application) -> None:
    if app.job_queue is None:
        logger.error("JobQueue فعال نیست. python-telegram-bot[job-queue] را نصب کنید.")
        return

    app.job_queue.run_daily(
        morning_reminder_job,
        time=time(hour=7, minute=0, tzinfo=TEHRAN_TZ),
        name="morning_reminder",
    )
    app.job_queue.run_daily(
        night_reminder_job,
        time=time(hour=21, minute=0, tzinfo=TEHRAN_TZ),
        name="night_reminder",
    )