import secrets
from datetime import date, datetime
from sqlalchemy import func, select
from app.db.database import AsyncSessionLocal
from app.db.models import JournalEntry, User
from app.time_utils import get_jalali_year, get_logical_date, now_tehran_naive


async def get_user(telegram_id: int) -> User | None:
    async with AsyncSessionLocal() as session:
        return await session.get(User, telegram_id)


async def get_or_create_user(
    telegram_id: int,
    full_name: str,
    username: str | None,
    auto_activate: bool = False,
) -> tuple[User, bool]:
    async with AsyncSessionLocal() as session:
        user = await session.get(User, telegram_id)
        if user:
            changed = False
            if user.full_name != full_name:
                user.full_name = full_name
                changed = True
            if user.username != username:
                user.username = username
                changed = True
            if auto_activate and user.status != "active":
                user.status = "active"
                user.activation_token = None
                changed = True
            if changed:
                await session.commit()
                await session.refresh(user)
            return user, False

        token = None if auto_activate else secrets.token_urlsafe(12)
        user = User(
            telegram_id=telegram_id,
            full_name=full_name,
            username=username,
            status="active" if auto_activate else "pending",
            activation_token=token,
            created_at=now_tehran_naive(),
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user, True


async def activate_user_by_token(token: str) -> User | None:
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.activation_token == token))
        user = result.scalar_one_or_none()
        if not user:
            return None
        user.status = "active"
        user.activation_token = None
        await session.commit()
        await session.refresh(user)
        return user


async def set_user_status(telegram_id: int, status: str) -> User | None:
    async with AsyncSessionLocal() as session:
        user = await session.get(User, telegram_id)
        if not user:
            return None
        user.status = status
        if status == "active":
            user.activation_token = None
        await session.commit()
        await session.refresh(user)
        return user


async def set_user_api_key(telegram_id: int, encrypted_key: str) -> None:
    async with AsyncSessionLocal() as session:
        user = await session.get(User, telegram_id)
        if user:
            user.encrypted_api_key = encrypted_key
            await session.commit()


async def get_users_by_status(status: str) -> list[User]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User).where(User.status == status).order_by(User.created_at.desc())
        )
        return list(result.scalars().all())


async def get_user_counts() -> dict[str, int]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User.status, func.count(User.telegram_id)).group_by(User.status)
        )
        counts = {"active": 0, "pending": 0, "banned": 0}
        for status, count in result.all():
            counts[status] = count
        return counts


async def add_journal_entry(
    user_id: int,
    content: str,
    input_type: str = "text",
    created_at: datetime | None = None,
) -> JournalEntry:
    now = created_at or now_tehran_naive()
    logical_date = get_logical_date(now)
    j_year = get_jalali_year(logical_date)

    async with AsyncSessionLocal() as session:
        entry = JournalEntry(
            user_id=user_id,
            journal_date=logical_date,
            jalali_year=j_year,
            created_at=now,
            input_type=input_type,
            content=content.strip(),
        )
        session.add(entry)
        await session.commit()
        await session.refresh(entry)
        return entry


async def get_entry_for_user(entry_id: int, user_id: int) -> JournalEntry | None:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(JournalEntry).where(
                JournalEntry.id == entry_id,
                JournalEntry.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()


async def update_entry_content(entry_id: int, user_id: int, new_content: str) -> JournalEntry | None:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(JournalEntry).where(
                JournalEntry.id == entry_id,
                JournalEntry.user_id == user_id,
            )
        )
        entry = result.scalar_one_or_none()
        if not entry:
            return None
        entry.content = new_content.strip()
        await session.commit()
        await session.refresh(entry)
        return entry


async def delete_entry(entry_id: int, user_id: int) -> bool:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(JournalEntry).where(
                JournalEntry.id == entry_id,
                JournalEntry.user_id == user_id,
            )
        )
        entry = result.scalar_one_or_none()
        if not entry:
            return False
        await session.delete(entry)
        await session.commit()
        return True


async def get_entries_by_date(user_id: int, target_date: date) -> list[JournalEntry]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(JournalEntry)
            .where(JournalEntry.user_id == user_id, JournalEntry.journal_date == target_date)
            .order_by(JournalEntry.created_at.asc())
        )
        return list(result.scalars().all())


async def get_entries_by_date_range(
    user_id: int, start_date: date, end_date: date
) -> list[JournalEntry]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(JournalEntry)
            .where(
                JournalEntry.user_id == user_id,
                JournalEntry.journal_date >= start_date,
                JournalEntry.journal_date <= end_date,
            )
            .order_by(JournalEntry.journal_date.asc(), JournalEntry.created_at.asc())
        )
        return list(result.scalars().all())


async def get_entries_by_jalali_year(user_id: int, jalali_year: int) -> list[JournalEntry]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(JournalEntry)
            .where(
                JournalEntry.user_id == user_id,
                JournalEntry.jalali_year == jalali_year,
            )
            .order_by(JournalEntry.journal_date.asc(), JournalEntry.created_at.asc())
        )
        return list(result.scalars().all())