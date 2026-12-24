from datetime import date, datetime, time
from typing import Optional

from sqlalchemy import Computed, Date, DateTime, Enum, ForeignKey, Integer, Time, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


class MockTest(Base):
    __tablename__ = "mock_tests"
    id: Mapped[int] = mapped_column(primary_key=True)
    test_date: Mapped[date] = mapped_column(Date)
    start_time: Mapped[time] = mapped_column(Time)
    capacity: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class MockTestBooking(Base):
    __tablename__ = "mock_test_bookings"
    id: Mapped[int] = mapped_column(primary_key=True)
    mock_test_id: Mapped[int] = mapped_column(ForeignKey("mock_tests.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(Enum("Confirmed", "Cancelled"), default="Confirmed")
    booked_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    # generated column maintained by MySQL - never written by the app
    active_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, Computed("CASE WHEN status = 'Confirmed' THEN user_id END", persisted=False))
    mock_test: Mapped["MockTest"] = relationship(lazy="joined")
