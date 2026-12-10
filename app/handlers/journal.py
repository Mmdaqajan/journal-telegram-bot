import html
import logging
from io import BytesIO
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes
from app.db.crud import (
    add_journal_entry,
    delete_entry,
    get_entries_by_date,
    get_entry_for_user,
    get_user,
    update_entry_content,
)
from app.handlers.onboarding import (
    API_KEY_GUIDE_TEXT,
    api_key_prompt_markup,
    handle_api_key_submission,
)
from app.security import decrypt_api_key
from app.services.gemini_stt import transcribe_voice
from app.time_utils import (
    format_jalali_full,
    format_time_hm,
    get_logical_date,
    now_tehran_naive,
)


logger = logging.getLogger(__name__)


MAX_VOICE_BYTES = 15 * 1024 * 1024  # 15MB


def _split_escaped_text(text: str, max_length: int = 3500) -> list[str]:
    chunks = []
    current = ""
    for character in text:
        escaped_character = html.escape(character)
        if current and len(current) + len(escaped_character) > max_length:
            chunks.append(current)
            current = ""
        current += escaped_character
    chunks.append(current)
    return chunks


def _entry_actions_markup(entry_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("✏️ ویرایش متن", callback_data=f"entry_edit:{entry_id}"),
                InlineKeyboardButton("🗑 حذف", callback_data=f"entry_del:{entry_id}"),
            ]
        ]
    )


async def _require_active_user(update: Update):
    user = await get_user(update.effective_user.id)
    if not user or user.status != "active":
        if update.message:
            await update.message.reply_text("⛔ اکانت شما فعال نیست. دستور /start را بزنید.")
        return None
    return user


async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return

    user = await _require_active_user(update)
    if not user:
        return

    text = update.message.text.strip()

    # ۱) حالت دریافت API Key (یا تشخیص هوشمند کلید AIza وقتی کاربر هنوز کلید ثبت نکرده)
    if context.user_data.get("awaiting_api_key") or (
        not user.encrypted_api_key and text.startswith("AIza") and len(text) >= 30 and " " not in text
    ):
        await handle_api_key_submission(update, context, text)
        return

    # ۲) حالت ویرایش یک یادداشت قبلی
    editing_id = context.user_data.get("editing_entry_id")
    if editing_id:
        updated = await update_entry_content(editing_id, user.telegram_id, text)
        context.user_data.pop("editing_entry_id", None)
        if not updated:
            await update.message.reply_text("❌ یادداشت مورد نظر پیدا نشد.")
            return
        await update.message.reply_text(
            f"✅ یادداشت ویرایش شد:\n\n"
            f"<code>[{html.escape(format_time_hm(updated.created_at))}]</code> "
            f"{html.escape(updated.content)}",
            parse_mode="HTML",
            reply_markup=_entry_actions_markup(updated.id),
        )
        return

    # ۳) ثبت یادداشت متنی جدید
    entry = await add_journal_entry(user_id=user.telegram_id, content=text, input_type="text")
    await update.message.reply_text(
        f"✅ ثبت شد ({format_jalali_full(entry.journal_date)} | ساعت {format_time_hm(entry.created_at)})",
        reply_markup=_entry_actions_markup(entry.id),
    )


async def handle_voice_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.voice:
        return

    user = await _require_active_user(update)
    if not user:
        return

    if not user.encrypted_api_key:
        await update.message.reply_text(
            "⚠️ برای تبدیل ویس به متن، اول باید کلید رایگان Google AI Studio خودت را تنظیم کنی:\n\n"
            + API_KEY_GUIDE_TEXT,
            parse_mode="HTML",
            disable_web_page_preview=True,
            reply_markup=api_key_prompt_markup(),
        )
        return

    api_key = decrypt_api_key(user.encrypted_api_key)
    if not api_key:
        await update.message.reply_text(
            "⚠️ کلید ذخیره‌شده قابل خواندن نیست. لطفاً دوباره با /set_key کلید را وارد کن."
        )
        return

    voice = update.message.voice
    if voice.file_size and voice.file_size > MAX_VOICE_BYTES:
        await update.message.reply_text("❌ حجم ویس بیش از ۱۵ مگابایت است. لطفاً کوتاه‌تر بفرست.")
        return

    status_msg = await update.message.reply_text("🎙 در حال تبدیل ویس به متن فارسی...")

    try:
        tg_file = await context.bot.get_file(voice.file_id)
        buffer = BytesIO()
        await tg_file.download_to_memory(out=buffer)
        audio_bytes = buffer.getvalue()

        mime_type = voice.mime_type or "audio/ogg"
        transcribed_text = await transcribe_voice(api_key, audio_bytes, mime_type=mime_type)
    except Exception as exc:
            logger.exception("Voice transcription failed")
            err = str(exc)
            err_lower = err.lower()
            if "location is not supported" in err_lower or "failed_precondition" in err_lower:
                reason = "آی‌پی فعلی کانتینر برای Gemini تحریم است (فیلترشکن را روی TUN بگذار یا لوکیشن را عوض کن)."
            elif "429" in err or "resource_exhausted" in err_lower or "quota" in err_lower:
                reason = "سهمیه رایگان کلید یا مدل فعلی پر شده است."
            elif "404" in err or "not_found" in err_lower:
                reason = "اسم مدل تنظیم‌شده در GEMINI_MODEL پیدا نشد."
            elif "api_key_invalid" in err_lower or "api key not valid" in err_lower:
                reason = "کلید API نامعتبر است. با /set_key دوباره ثبت کن."
            else:
                reason = f"جزئیات خطا:\n{err[:300]}"

            await status_msg.edit_text(f"❌ تبدیل ویس با خطا مواجه شد.\n\n{reason}")
            return

    entry = await add_journal_entry(
        user_id=user.telegram_id,
        content=transcribed_text,
        input_type="voice",
    )

    await status_msg.edit_text(
        f"✅ ویس ثبت شد ({format_jalali_full(entry.journal_date)} | ساعت {format_time_hm(entry.created_at)}):\n\n"
        f"{entry.content}",
        reply_markup=_entry_actions_markup(entry.id),
    )


async def entry_action_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    action, raw_id = query.data.split(":", 1)
    entry_id = int(raw_id)
    user_id = query.from_user.id

    if action == "entry_del":
        deleted = await delete_entry(entry_id, user_id)
        if deleted:
            await query.edit_message_text("🗑 یادداشت حذف شد.")
        else:
            await query.edit_message_text("این یادداشت قبلاً حذف شده است.")
        return

    if action == "entry_edit":
        entry = await get_entry_for_user(entry_id, user_id)
        if not entry:
            await query.edit_message_text("این یادداشت پیدا نشد.")
            return
        context.user_data["editing_entry_id"] = entry_id
        await query.message.reply_text(
            "✏️ متن اصلاح‌شده را همین‌جا بفرست تا جایگزین شود (یا /cancel بزن):"
        )


async def today_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await _require_active_user(update)
    if not user:
        return

    logical_today = get_logical_date(now_tehran_naive())
    entries = await get_entries_by_date(user.telegram_id, logical_today)

    if not entries:
        await update.message.reply_text(
            f"📅 {format_jalali_full(logical_today)}\n\nهنوز یادداشتی برای امروز ثبت نکردی."
        )
        return

    header = f"📅 <b>{html.escape(format_jalali_full(logical_today))}</b>\n\n"
    messages = []
    current_message = header
    for entry in entries:
        time_text = html.escape(format_time_hm(entry.created_at))
        for content_chunk in _split_escaped_text(entry.content):
            line = f"<code>[{time_text}]</code> {content_chunk}\n"
            if len(current_message) + len(line) > 4000:
                messages.append(current_message)
                current_message = ""
            current_message += line

    if current_message:
        messages.append(current_message)

    for message in messages:
        await update.message.reply_text(message, parse_mode="HTML")