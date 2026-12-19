"""ORM-модели FinGame: пользователь, траты, питомец, гардероб и задания."""
from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    daily_limit: Mapped[float] = mapped_column(Float, default=600.0)
    coins: Mapped[int] = mapped_column(Integer, default=20)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    expenses: Mapped[list[Expense]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    pet: Mapped[Pet | None] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )
    accessories: Mapped[list[OwnedAccessory]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    task_claims: Mapped[list[TaskClaim]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Expense(Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    amount: Mapped[float] = mapped_column(Float)
    category: Mapped[str] = mapped_column(String(40))
    note: Mapped[str] = mapped_column(String(200), default="")
    spent_at: Mapped[date] = mapped_column(Date, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="expenses")


class Pet(Base):
    __tablename__ = "pets"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )
    name: Mapped[str] = mapped_column(String(40), default="Плюша")
    satiety: Mapped[int] = mapped_column(Integer, default=80)
    joy: Mapped[int] = mapped_column(Integer, default=80)
    last_tick_date: Mapped[date] = mapped_column(Date, default=date.today)
    last_play_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    user: Mapped[User] = relationship(back_populates="pet")


class OwnedAccessory(Base):
    __tablename__ = "owned_accessories"
    __table_args__ = (UniqueConstraint("user_id", "accessory_key", name="uq_user_accessory"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    accessory_key: Mapped[str] = mapped_column(String(40))
    equipped: Mapped[bool] = mapped_column(Boolean, default=False)
    purchased_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="accessories")


class TaskClaim(Base):
    __tablename__ = "task_claims"
    __table_args__ = (
        UniqueConstraint("user_id", "task_key", "claim_date", name="uq_user_task_day"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    task_key: Mapped[str] = mapped_column(String(40))
    claim_date: Mapped[date] = mapped_column(Date, default=date.today)
    reward: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="task_claims")
