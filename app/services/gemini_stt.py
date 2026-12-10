import asyncio
from google import genai
from google.genai import types
from app.config import GEMINI_MODEL

TRANSCRIPTION_PROMPT = (
    "این یک یادداشت صوتی ژورنال روزانه به زبان فارسی است. "
    "لطفاً دقیقاً همان صحبت‌های گوینده را به متن فارسی روان، با علائم نگارشی درست "
    "(نقطه، ویرگول، علامت سوال) و بدون حذف معنی پیاده‌سازی کن. "
    "تپق‌های صوتی بی‌معنی مثل «اِاِاِ» را حذف کن، ولی لحن و کلمات خود کاربر را حفظ کن. "
    "فقط خود متن پیاده‌سازی‌شده را خروجی بده و هیچ توضیح اضافه، مقدمه یا گیومه‌ای ننویس."
)


def _validate_key_sync(api_key: str) -> tuple[bool, str]:
    try:
        client = genai.Client(api_key=api_key)
        # فراخوانی سبک برای تایید اعتبار کلید بدون مصرف توکن تولید متن
        next(iter(client.models.list()), None)
        return True, ""
    except Exception as exc:
        return False, str(exc)


async def validate_gemini_key(api_key: str) -> tuple[bool, str]:
    return await asyncio.to_thread(_validate_key_sync, api_key)


def _transcribe_sync(api_key: str, audio_bytes: bytes, mime_type: str = "audio/ogg") -> str:
    clean_mime = (mime_type or "audio/ogg").split(";")[0].strip()
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=[
            types.Part.from_bytes(data=audio_bytes, mime_type=clean_mime),
            TRANSCRIPTION_PROMPT,
        ],
    )
    text = (response.text or "").strip()
    if not text:
        raise ValueError("متنی از ویس استخراج نشد.")
    return text


async def transcribe_voice(api_key: str, audio_bytes: bytes, mime_type: str = "audio/ogg") -> str:
    return await asyncio.to_thread(_transcribe_sync, api_key, audio_bytes, mime_type)