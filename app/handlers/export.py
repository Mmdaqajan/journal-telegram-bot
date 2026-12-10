import time
from datetime import timedelta
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes
from app.config import ADMIN_ID, YEARLY_EXPORT_COOLDOWN_SECONDS
from app.db.crud import (
    get_entries_by_date_range,
    get_entries_by_jalali_year,
    get_user,
)
from app.services.pdf_generator import generate_journal_pdf
from app.time_utils import (
    current_jalali_year,
    get_logical_date,
    now_tehran_naive,
    to_persian_digits,
)

# ذخیره زمان آخرین خروجی برای کاربران غیرادمین
_last_export: dict[int, float] = {}


def _format_duration(seconds: int) -> str:
    hours, remainder = divmod(max(1, seconds), 3600)
    minutes = (remainder + 59) // 60
    if minutes == 60:
        hours += 1
        minutes = 0
    parts = []
    if hours:
        parts.append(f"{to_persian_digits(hours)} ساعت")
    if minutes:
        parts.append(f"{to_persian_digits(minutes)} دقیقه")
    return " و ".join(parts) or "۱ دقیقه"


async def export_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await get_user(update.effective_user.id)
    if not user or user.status != "active":
        await update.message.reply_text("⛔ اکانت شما فعال نیست. دستور /start را بزنید.")
        return

    cur_year = current_jalali_year()
    prev_year = cur_year - 1

    keyboard = [
        [InlineKeyboardButton("📄 ۳۰ روز گذشته (سریع و سبک)", callback_data="exp:30d")],
        [
            InlineKeyboardButton(
                f"📚 کل سال جاری ({to_persian_digits(cur_year)})",
                callback_data=f"exp:year:{cur_year}",
            )
        ],
        [
            InlineKeyboardButton(
                f"🗂 کل سال گذشته ({to_persian_digits(prev_year)})",
                callback_data=f"exp:year:{prev_year}",
            )
        ],
    ]
    await update.message.reply_text(
        "بازه خروجی PDF را انتخاب کن:",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def export_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    user = await get_user(query.from_user.id)
    if not user or user.status != "active":
        await query.edit_message_text("⛔ دسترسی غیرمجاز.")
        return

    parts = query.data.split(":")
    mode = parts[1]
    if mode not in ("30d", "year"):
        return

    is_admin = user.telegram_id == ADMIN_ID

    # بررسی محدودیت زمانی فقط برای کاربران غیرادمین
    if not is_admin:
        now_ts = time.monotonic()
        last_ts = _last_export.get(user.telegram_id, 0.0)
        remaining = int(YEARLY_EXPORT_COOLDOWN_SECONDS - (now_ts - last_ts))
        if last_ts > 0 and remaining > 0:
            limit_str = _format_duration(YEARLY_EXPORT_COOLDOWN_SECONDS)
            wait_str = _format_duration(remaining)
            await query.edit_message_text(
                f"⏳ برای جلوگیری از فشار روی سرور، دریافت خروجی PDF هر {limit_str} یک‌بار ممکن است.\n"
                f"لطفاً حدود {wait_str} دیگر دوباره تلاش کن."
            )
            return

    if mode == "30d":
        logical_today = get_logical_date(now_tehran_naive())
        start_date = logical_today - timedelta(days=29)
        entries = await get_entries_by_date_range(user.telegram_id, start_date, logical_today)
        title = "ژورنال روزانه — ۳۰ روز گذشته"
        filename = f"journal_last_30_days_{logical_today.isoformat()}.pdf"
    else:
        target_year = int(parts[2])
        entries = await get_entries_by_jalali_year(user.telegram_id, target_year)
        title = f"ژورنال روزانه — سال {to_persian_digits(target_year)}"
        filename = f"journal_{target_year}.pdf"

    if not entries:
        await query.edit_message_text("📭 در این بازه زمانی هیچ یادداشتی ثبت نشده است.")
        return

    await query.edit_message_text("⏳ در حال صفحه‌بندی و ساخت فایل PDF...")

    try:
        pdf_buffer = await generate_journal_pdf(
            title=title,
            author_name=user.full_name,
            entries=entries,
        )
        pdf_buffer.name = filename
        await query.message.reply_document(
            document=pdf_buffer,
            filename=filename,
            caption=f"✅ {title}",
        )
        # ثبت زمان آخرین خروجی فقط پس از ارسال موفق و برای کاربران غیرادمین
        if not is_admin:
            _last_export[user.telegram_id] = time.monotonic()
        await query.delete_message()
    except Exception:
        await query.edit_message_text("❌ در ساخت فایل PDF خطایی رخ داد. لطفاً دوباره امتحان کن.")