from datetime import date, datetime
from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.database import Base
from app.time_utils import now_tehran_naive


class User(Base):
    __tablename__ = "users"

    telegram_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str | None] = mapped_column(String(128), nullable=True)
    full_name: Mapped[str] = mapped_column(String(256), default="")
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)  # pending | active | banned
    activation_token: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)
    encrypted_api_key: Mapped[str | None] = mapped_column(Text, nullable=True)

    # فیلدهای آماده برای شخصی‌سازی آینده (فعلاً NULL می‌مانند و از پیش‌فرض کد خوانده می‌شوند)
    morning_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    night_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_tehran_naive)

    entries: Mapped[list["JournalEntry"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )


class JournalEntry(Base):
    __tablename__ = "journal_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.telegram_id", ondelete="CASCADE"), nullable=False)
    journal_date: Mapped[date] = mapped_column(Date, nullable=False)
    jalali_year: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    input_type: Mapped[str] = mapped_column(String(16), default="text")  # text | voice
    content: Mapped[str] = mapped_column(Text, nullable=False)

    user: Mapped["User"] = relationship(back_populates="entries")

    __table_args__ = (
        Index("ix_entries_user_date", "user_id", "journal_date"),
        Index("ix_entries_user_jyear", "user_id", "jalali_year"),
    )