import html
from telegram import Update
from telegram.ext import ContextTypes
from app.config import ADMIN_ID
from app.db.crud import activate_user_by_token, get_or_create_user
from app.handlers.onboarding import API_KEY_GUIDE_TEXT, api_key_prompt_markup

MAIN_HELP_TEXT = (
    "📓 <b>ربات ژورنال روزانه آماده است</b>\n\n"
    "• هر <b>متن</b> یا <b>ویسی</b> بفرستی، با ساعت دقیق ثبت می‌شود.\n"
    "• روز ژورنال از <b>۰۵:۰۰ صبح</b> شروع می‌شود (پیام‌های تا قبل از ۵ صبح برای روز قبل ثبت می‌شوند).\n\n"
    "<b>دستورات:</b>\n"
    "/today - مشاهده یادداشت‌های امروز\n"
    "/export - دریافت خروجی PDF (۳۰ روز / سال جاری / سال قبل)\n"
    "/set_key - ثبت یا تغییر کلید Gemini برای ویس\n"
    "/cancel - لغو عملیات فعلی"
)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    tg_user = update.effective_user
    if not tg_user or not update.message:
        return

    # ۱) بررسی لینک فعال‌سازی وقتی ادمین روی آن کلیک می‌کند
    if context.args and context.args[0].startswith("act_"):
        token = context.args[0].removeprefix("act_")
        if tg_user.id != ADMIN_ID:
            await update.message.reply_text("⛔ این لینک فقط برای تایید توسط مدیر ربات است.")
            return

        activated_user = await activate_user_by_token(token)
        if not activated_user:
            await update.message.reply_text("❌ این لینک نامعتبر است یا قبلاً استفاده شده.")
            return

        safe_name = html.escape(activated_user.full_name or "")
        safe_user = (
            html.escape(f"@{activated_user.username}")
            if activated_user.username
            else "بدون یوزرنیم"
        )
        await update.message.reply_text(
            f"✅ اکانت <b>{safe_name}</b> ({safe_user} | "
            f"<code>{activated_user.telegram_id}</code>) فعال شد.",
            parse_mode="HTML",
        )

        # ارسال پیام خوش‌آمد و راهنمای API Key به کاربر فعال‌شده
        try:
            await context.bot.send_message(
                chat_id=activated_user.telegram_id,
                text="🎉 اکانت تو با موفقیت فعال شد!\n\n" + API_KEY_GUIDE_TEXT,
                parse_mode="HTML",
                disable_web_page_preview=True,
                reply_markup=api_key_prompt_markup(),
            )
        except Exception:
            await update.message.reply_text("⚠️ اکانت فعال شد ولی ارسال پیام به کاربر ناموفق بود.")
        return

    # ۲) ثبت یا دریافت کاربر
    is_admin = tg_user.id == ADMIN_ID
    user, _ = await get_or_create_user(
        telegram_id=tg_user.id,
        full_name=tg_user.full_name or "",
        username=tg_user.username,
        auto_activate=is_admin,
    )

    if user.status == "banned":
        await update.message.reply_text("⛔ دسترسی شما به این ربات مسدود شده است.")
        return

    if user.status == "pending":
        bot_username = context.bot.username
        activation_link = f"https://t.me/{bot_username}?start=act_{user.activation_token}"
        await update.message.reply_text(
            "سلام 👋\n"
            "حساب کاربری تو ساخته شد ولی هنوز <b>غیرفعال</b> است.\n\n"
            "برای فعال‌سازی، لینک زیر را کپی کن و برای مدیر ربات بفرست:\n\n"
            f"<code>{html.escape(activation_link)}</code>",
            parse_mode="HTML",
        )
        return

    # کاربر فعال است
    await update.message.reply_text(MAIN_HELP_TEXT, parse_mode="HTML")
    if not user.encrypted_api_key:
        await update.message.reply_text(
            API_KEY_GUIDE_TEXT,
            parse_mode="HTML",
            disable_web_page_preview=True,
            reply_markup=api_key_prompt_markup(),
        )


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("awaiting_api_key", None)
    context.user_data.pop("editing_entry_id", None)
    await update.message.reply_text("عملیات فعلی لغو شد.")