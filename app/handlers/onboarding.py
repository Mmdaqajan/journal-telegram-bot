from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes
from app.db.crud import get_user, set_user_api_key
from app.security import encrypt_api_key
from app.services.gemini_stt import validate_gemini_key

API_KEY_GUIDE_TEXT = (
    "🔑 <b>تنظیم کلید هوش مصنوعی (برای تبدیل ویس به متن)</b>\n\n"
    "برای اینکه ویس‌هایت رایگان و با کیفیت بالا به متن فارسی تبدیل شوند، "
    "فقط یک بار کلید رایگان Google AI Studio خودت را بساز:\n\n"
    "۱️⃣ فیلترشکن را روشن کن و وارد این لینک شو:\n"
    "https://aistudio.google.com/apikey\n\n"
    "۲️⃣ با جیمیل خودت وارد شو و روی دکمه <b>Create API key</b> بزن.\n"
    "۳️⃣ کلید ساخته‌شده (که با <code>AIza</code> شروع می‌شود) را کپی کن.\n"
    "۴️⃣ روی دکمه زیر بزن و کلید را همین‌جا بفرست.\n\n"
    "🔒 پیام تو بلافاصله پس از دریافت از چت پاک می‌شود و کلیدت به صورت رمزنگاری‌شده ذخیره می‌گردد.\n"
    "<i>(ضمناً ژورنال متنی بدون این کلید هم همین الان کار می‌کند.)</i>"
)


def api_key_prompt_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("🔑 وارد کردن / تغییر API Key", callback_data="start_set_key")]]
    )


async def set_key_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await get_user(update.effective_user.id)
    if not user or user.status != "active":
        await update.message.reply_text(
            API_KEY_GUIDE_TEXT + "\n\n👇 الان کلید API خودت را بفرست (یا /cancel بزن):",
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
        return

    context.user_data["awaiting_api_key"] = True
    await update.message.reply_text(
        API_KEY_GUIDE_TEXT + "\n\n👇 الان کلید API خودت را بفرست (یا /cancel بزن):",
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


async def start_set_key_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    context.user_data["awaiting_api_key"] = True
    await query.message.reply_text(
        "👇 کلید Google AI Studio خودت را همین‌جا پیست کن و بفرست (پیام فوراً پاک می‌شود).\n"
        "برای انصراف /cancel را بزن."
    )


async def handle_api_key_submission(
    update: Update, context: ContextTypes.DEFAULT_TYPE, raw_key: str
) -> None:
    # پاک کردن فوری پیام کاربر تا کلید در تاریخچه تلگرام نماند
    try:
        await update.message.delete()
    except Exception:
        pass

    candidate = raw_key.strip()
    if len(candidate) < 20 or " " in candidate:
        await update.effective_chat.send_message(
            "❌ این متن شبیه یک API Key معتبر نیست. دوباره بفرست یا برای لغو /cancel را بزن."
        )
        return

    status_msg = await update.effective_chat.send_message("⏳ در حال بررسی اعتبار کلید...")
    is_valid, err = await validate_gemini_key(candidate)

    if not is_valid:
        await status_msg.edit_text(
            "❌ کلید معتبر نبود یا ارتباط با Google AI Studio برقرار نشد.\n"
            "مطمئن شو کلید را کامل کپی کرده‌ای و دوباره بفرست (یا /cancel بزن)."
        )
        return

    encrypted = encrypt_api_key(candidate)
    await set_user_api_key(update.effective_user.id, encrypted)
    context.user_data.pop("awaiting_api_key", None)

    await status_msg.edit_text(
        "✅ کلید API با موفقیت رمزنگاری و ذخیره شد!\n\n"
        "از الان هر <b>ویس</b> یا <b>متنی</b> بفرستی مستقیم در ژورنال امروزت ثبت می‌شود.",
        parse_mode="HTML",
    )