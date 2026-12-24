from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(150), unique=True)
    username: Mapped[Optional[str]] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(Enum("student", "teacher", "admin"), default="student")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    profile: Mapped[Optional["UserProfile"]] = relationship(back_populates="user", uselist=False,
                                                            cascade="all, delete-orphan")


class UserProfile(Base):
    __tablename__ = "user_profiles"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    has_previous_ielts: Mapped[bool] = mapped_column(Boolean, default=False)
    previous_overall: Mapped[Optional[Decimal]] = mapped_column(Numeric(2, 1))
    listening_band: Mapped[Optional[Decimal]] = mapped_column(Numeric(2, 1))
    reading_band: Mapped[Optional[Decimal]] = mapped_column(Numeric(2, 1))
    writing_band: Mapped[Optional[Decimal]] = mapped_column(Numeric(2, 1))
    speaking_band: Mapped[Optional[Decimal]] = mapped_column(Numeric(2, 1))
    target_band: Mapped[Optional[Decimal]] = mapped_column(Numeric(2, 1))
    test_date: Mapped[Optional[date]] = mapped_column(Date)
    prep_level: Mapped[Optional[str]] = mapped_column(
        Enum("Beginner", "Intermediate", "Upper-Intermediate", "Advanced"))
    daily_study_hours: Mapped[Optional[Decimal]] = mapped_column(Numeric(3, 1))
    user: Mapped["User"] = relationship(back_populates="profile")


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"
    jti: Mapped[str] = mapped_column(String(36), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class ActivityLog(Base):
    __tablename__ = "activity_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    user: Mapped[Optional["User"]] = relationship()


class SiteSetting(Base):
    __tablename__ = "site_settings"
    setting_key: Mapped[str] = mapped_column(String(50), primary_key=True)
    setting_value: Mapped[str] = mapped_column(String(255))
