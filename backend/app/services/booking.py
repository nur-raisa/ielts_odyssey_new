from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import settings
from ..models import MockTest, MockTestBooking, User
from ..utils.timeutil import hhmm, now_local
from . import activity


def start_dt(m: MockTest) -> datetime:
    return datetime.combine(m.test_date, m.start_time)


def confirmed_count(db: Session, mock_id: int) -> int:
    return db.scalar(select(func.count()).select_from(MockTestBooking)
                     .where(MockTestBooking.mock_test_id == mock_id, MockTestBooking.status == "Confirmed")) or 0


def book_seat(db: Session, user: User, mock_id: int) -> MockTestBooking:
    """Reserve a seat. The session row is locked (SELECT ... FOR UPDATE) so concurrent requests for the same
    session are processed one at a time and capacity can never be exceeded."""
    mock = db.execute(select(MockTest).where(MockTest.id == mock_id).with_for_update()).scalar_one_or_none()
    if mock is None:
        raise HTTPException(404, "Mock test session not found")
    if start_dt(mock) <= now_local():
        raise HTTPException(400, "This session has already started or finished")
    if confirmed_count(db, mock_id) >= mock.capacity:
        raise HTTPException(409, "This session is full")
    if db.scalar(select(MockTestBooking.id).where(MockTestBooking.mock_test_id == mock_id,
                                                  MockTestBooking.user_id == user.id,
                                                  MockTestBooking.status == "Confirmed")):
        raise HTTPException(409, "You have already booked this session")
    clash = db.scalar(select(MockTestBooking.id).join(MockTest, MockTest.id == MockTestBooking.mock_test_id)
                      .where(and_(MockTestBooking.user_id == user.id, MockTestBooking.status == "Confirmed",
                                  MockTest.test_date == mock.test_date, MockTest.start_time == mock.start_time)))
    if clash:
        raise HTTPException(409, "You already have a booking at that date and time")
    booking = MockTestBooking(mock_test_id=mock_id, user_id=user.id, status="Confirmed")
    db.add(booking)
    activity.log(db, user.id, "booking_created",
                 f"{user.name} booked a mock test on {mock.test_date.isoformat()} at {hhmm(mock.start_time)}")
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "You have already booked this session")
    db.refresh(booking)
    return booking


def cancel_booking(db: Session, actor: User, booking_id: int) -> MockTestBooking:
    b = db.execute(select(MockTestBooking).where(MockTestBooking.id == booking_id).with_for_update()
                   ).scalar_one_or_none()
    if b is None or (actor.role == "student" and b.user_id != actor.id):
        raise HTTPException(404, "Booking not found")          # 404 (not 403) so ids of others are not revealed
    if b.status == "Cancelled":
        raise HTTPException(409, "This booking is already cancelled")
    start = start_dt(b.mock_test)
    now = now_local()
    if start <= now:
        raise HTTPException(400, "This session has already started or finished and cannot be cancelled")
    if actor.role == "student" and (start - now).total_seconds() < settings.CANCEL_CUTOFF_HOURS * 3600:
        raise HTTPException(400, f"Bookings can only be cancelled at least {settings.CANCEL_CUTOFF_HOURS} hours "
                                 f"before the session starts")
    b.status = "Cancelled"
    b.cancelled_at = now
    owner = db.get(User, b.user_id)
    who = owner.name if owner else "A student"
    activity.log(db, actor.id, "booking_cancelled",
                 f"{who}'s mock test booking on {b.mock_test.test_date.isoformat()} at "
                 f"{hhmm(b.mock_test.start_time)} was cancelled")
    db.commit()
    return b


def booking_out(b: MockTestBooking) -> dict:
    start = start_dt(b.mock_test)
    now = now_local()
    upcoming = start > now
    can_cancel = (b.status == "Confirmed" and upcoming
                  and (start - now).total_seconds() >= settings.CANCEL_CUTOFF_HOURS * 3600)
    return {"id": b.id, "mock_test_id": b.mock_test_id, "date": b.mock_test.test_date.isoformat(),
            "time": hhmm(b.mock_test.start_time), "status": b.status, "is_upcoming": upcoming,
            "can_cancel": can_cancel, "booked_at": b.booked_at.isoformat() if b.booked_at else None,
            "cancelled_at": b.cancelled_at.isoformat() if b.cancelled_at else None}
