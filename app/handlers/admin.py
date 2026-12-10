import html
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes
from app.config import ADMIN_ID
from app.db.crud import get_user_counts, get_users_by_status, set_user_status
from app.handlers.onboarding import API_KEY_GUIDE_TEXT, api_key_prompt_markup


def _is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_admin(update.effective_user.id):
        return

    counts = await get_user_counts()
    text = (
        "🛠 <b>پنل مدیریت</b>\n\n"
        f"✅ فعال: {counts['active']}\n"
        f"⏳ در انتظار تایید: {counts['pending']}\n"
        f"⛔ مسدود: {counts['banned']}"
    )
    keyboard = [
        [InlineKeyboardButton("⏳ لیست در انتظار تایید", callback_data="adm:list:pending")],
        [InlineKeyboardButton("✅ لیست کاربران فعال", callback_data="adm:list:active")],
        [InlineKeyboardButton("⛔ لیست مسدودها", callback_data="adm:list:banned")],
    ]
    await update.message.reply_text(
        text,
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not _is_admin(query.from_user.id):
        await query.answer("غیرمجاز", show_alert=True)
        return

    await query.answer()
    parts = query.data.split(":")

    if parts[1] == "list":
        status = parts[2]
        users = await get_users_by_status(status)
        if not users:
            await query.edit_message_text("کاربری در این بخش وجود ندارد.")
            return

        keyboard = []
        for u in users[:20]:
            label = f"{u.full_name} (@{u.username})" if u.username else f"{u.full_name} ({u.telegram_id})"
            if status == "pending":
                keyboard.append([InlineKeyboardButton(f"✅ فعال‌سازی: {label}", callback_data=f"adm:set:active:{u.telegram_id}")])
            elif status == "active" and u.telegram_id != ADMIN_ID:
                keyboard.append([InlineKeyboardButton(f"⛔ مسدود کردن: {label}", callback_data=f"adm:set:banned:{u.telegram_id}")])
            elif status == "banned":
                keyboard.append([InlineKeyboardButton(f"♻️ رفع مسدودیت: {label}", callback_data=f"adm:set:active:{u.telegram_id}")])

        if not keyboard:
            await query.edit_message_text("فقط خودت (ادمین) در این لیست هستی.")
            return

        await query.edit_message_text(
            "روی کاربر مورد نظر کلیک کن:",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )
        return

    if parts[1] == "set":
        new_status = parts[2]
        target_id = int(parts[3])
        if target_id == ADMIN_ID:
            await query.edit_message_text("تغییر وضعیت ادمین مجاز نیست.")
            return

        user = await set_user_status(target_id, new_status)
        if not user:
            await query.edit_message_text("کاربر پیدا نشد.")
            return

        safe_name = html.escape(user.full_name or "")
        safe_status = html.escape(new_status)
        await query.edit_message_text(
            f"✅ وضعیت <b>{safe_name}</b> به <code>{safe_status}</code> تغییر کرد.",
            parse_mode="HTML",
        )

        if new_status == "active":
            try:
                await context.bot.send_message(
                    chat_id=user.telegram_id,
                    text="🎉 اکانت تو فعال شد!\n\n" + API_KEY_GUIDE_TEXT,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                    reply_markup=api_key_prompt_markup(),
                )
            except Exception:
                pass