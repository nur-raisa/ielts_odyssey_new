from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Computed, Date, DateTime, Enum, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


class IeltsPerformance(Base):
    __tablename__ = "ielts_performance"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    test_date: Mapped[date] = mapped_column(Date)
    attempt_type: Mapped[str] = mapped_column(Enum("Mock", "Official"), default="Mock")
    listening: Mapped[Decimal] = mapped_column(Numeric(2, 1))
    reading: Mapped[Decimal] = mapped_column(Numeric(2, 1))
    writing: Mapped[Decimal] = mapped_column(Numeric(2, 1))
    speaking: Mapped[Decimal] = mapped_column(Numeric(2, 1))
    overall: Mapped[Decimal] = mapped_column(Numeric(2, 1))
    remarks: Mapped[Optional[str]] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class StudyPlan(Base):
    __tablename__ = "study_plans"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    target_band: Mapped[Decimal] = mapped_column(Numeric(2, 1))
    daily_study_hours: Mapped[Decimal] = mapped_column(Numeric(3, 1))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Enum("Active", "Completed", "Archived"), default="Active")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    active_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, Computed("CASE WHEN status = 'Active' THEN user_id END", persisted=False))
    tasks: Mapped[list["PlanTask"]] = relationship(back_populates="plan", cascade="all, delete-orphan",
                                                   order_by="PlanTask.due_date, PlanTask.id")


class PlanTask(Base):
    __tablename__ = "plan_tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("study_plans.id", ondelete="CASCADE"))
    module_id: Mapped[int] = mapped_column(ForeignKey("ielts_modules.id"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[Optional[str]] = mapped_column(Text)
    due_date: Mapped[date] = mapped_column(Date)
    is_done: Mapped[bool] = mapped_column(Boolean, default=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    plan: Mapped["StudyPlan"] = relationship(back_populates="tasks")
