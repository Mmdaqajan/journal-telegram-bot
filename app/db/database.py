from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from app.config import DATABASE_URL


class Base(DeclarativeBase):
    pass


def _prepare_async_url(raw_url: str) -> tuple[str, dict]:
    """
    سازگار کردن خودکار لینک دیتابیس (SQLite لوکال یا Neon PostgreSQL).
    asyncpg پارامتر sslmode در کوئری‌استرینگ را نمی‌پذیرد و باید از طریق connect_args تنظیم شود.
    """
    if raw_url.startswith("sqlite"):
        return raw_url, {}

    url = raw_url
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+asyncpg://", 1)
    elif url.startswith("postgresql://") and "+asyncpg" not in url:
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)

    parsed = urlparse(url)
    query_params = dict(parse_qsl(parsed.query))
    connect_args = {}

    sslmode = query_params.pop("sslmode", None)
    query_params.pop("channel_binding", None)

    if sslmode in ("require", "verify-ca", "verify-full") or (
        parsed.hostname and parsed.hostname not in ("localhost", "127.0.0.1")
    ):
        connect_args["ssl"] = "require"

    clean_url = urlunparse(parsed._replace(query=urlencode(query_params)))
    return clean_url, connect_args


ASYNC_DB_URL, CONNECT_ARGS = _prepare_async_url(DATABASE_URL)

engine = create_async_engine(
    ASYNC_DB_URL,
    echo=False,
    pool_pre_ping=True,
    connect_args=CONNECT_ARGS,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db() -> None:
    from app.db import models  # noqa: F401
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)