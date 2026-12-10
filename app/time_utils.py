from datetime import date, datetime, timedelta
import jdatetime
from app.config import DAY_START_HOUR, TEHRAN_TZ

PERSIAN_WEEKDAYS = [
    "شنبه",
    "یک‌شنبه",
    "دوشنبه",
    "سه‌شنبه",
    "چهارشنبه",
    "پنج‌شنبه",
    "جمعه",
]

PERSIAN_MONTHS = [
    "",
    "فروردین",
    "اردیبهشت",
    "خرداد",
    "تیر",
    "مرداد",
    "شهریور",
    "مهر",
    "آبان",
    "آذر",
    "دی",
    "بهمن",
    "اسفند",
]


# we dont need persian digits for now, because we are using english digits in the bot


_PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
def to_persian_digits(value: str | int) -> str:
    return str(value).translate(_PERSIAN_DIGITS)


def now_tehran_naive() -> datetime:
    """زمان فعلی تهران بدون tzinfo برای سازگاری یکسان بین SQLite و PostgreSQL."""
    return datetime.now(TEHRAN_TZ).replace(tzinfo=None)


def get_logical_date(dt: datetime) -> date:
    """اگر ساعت قبل از ۵ صبح باشد، تاریخ منطقی برابر با روز قبل است."""
    if dt.hour < DAY_START_HOUR:
        return (dt - timedelta(days=1)).date()
    return dt.date()


def get_jalali_year(g_date: date) -> int:
    return jdatetime.date.fromgregorian(date=g_date).year


def current_jalali_year() -> int:
    logical_today = get_logical_date(now_tehran_naive())
    return get_jalali_year(logical_today)


def format_jalali_full(g_date: date) -> str:
    """مثال خروجی: پنج‌شنبه ۲۰ آذر ۱۴۰۵"""
    j_date = jdatetime.date.fromgregorian(date=g_date)
    weekday = PERSIAN_WEEKDAYS[j_date.weekday()]
    month = PERSIAN_MONTHS[j_date.month]
    return to_persian_digits(f"{weekday} {j_date.day} {month} {j_date.year}")


def format_time_hm(dt: datetime) -> str:
    """مثال خروجی: ۲۱:۰۵"""
    return to_persian_digits(dt.strftime("%H:%M"))