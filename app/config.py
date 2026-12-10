import os
from pathlib import Path
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "").strip()
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./journal.db").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
PORT = int(os.getenv("PORT", "7860"))

TEHRAN_TZ = ZoneInfo("Asia/Tehran")
DAY_START_HOUR = 5  # شروع روز ژورنال: ساعت ۰۵:۰۰ صبح (۰۰:۰۰ تا ۰۴:۵۹ متعلق به روز قبل)

# متن‌های پیش‌فرض یادآورها (وقتی ستون‌های متناظر کاربر در دیتابیس NULL باشند)
DEFAULT_MORNING_PROMPT = (
    "صبح بخیر ☀️\n"
    "برنامه‌ات برای امروز چیه؟ سه کار مهمی که می‌خوای امروز انجام بدی رو بنویس یا ویس بفرست."
)

DEFAULT_NIGHT_PROMPT = (
    "خسته نباشی 🌙\n"
    "امروزت چطور گذشت؟ بهترین اتفاق امروز، چیزهایی که یاد گرفتی یا هر حسی که داری رو ثبت کن."
)

# محدودیت زمانی خروجی PDF سالانه (ثانیه) برای جلوگیری از فشار ناخواسته 
# equals to 18 hours
YEARLY_EXPORT_COOLDOWN_SECONDS = 7200


def validate_config() -> None:
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN در فایل .env تنظیم نشده است.")
    if not ADMIN_ID:
        raise ValueError("ADMIN_ID در فایل .env تنظیم نشده است.")
    if not ENCRYPTION_KEY:
        raise ValueError(
            "ENCRYPTION_KEY تنظیم نشده است. با این دستور یکی بساز:\n"
            'python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
        )