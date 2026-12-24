from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies.auth import get_current_user, require_staff
from ..models import MockTest, MockTestBooking, User
from ..schemas.booking import MockTestIn
from ..services import activity
from ..services.booking import book_seat, booking_out, cancel_booking, confirmed_count
from ..services.serializers import mock_out
from ..utils.timeutil import now_local

router = APIRouter(prefix="/mock-tests", tags=["Mock Tests & Bookings"])


def _build(db: Session, mocks: list[MockTest], user: User) -> list[dict]:
    ids = [m.id for m in mocks]
    if not ids:
        return []
    counts = dict(db.execute(select(MockTestBooking.mock_test_id, func.count()).where(
        MockTestBooking.mock_test_id.in_(ids), MockTestBooking.status == "Confirmed")
        .group_by(MockTestBooking.mock_test_id)).all())
    mine = dict(db.execute(select(MockTestBooking.mock_test_id, MockTestBooking.id).where(
        MockTestBooking.mock_test_id.in_(ids), MockTestBooking.user_id == user.id,
        MockTestBooking.status == "Confirmed")).all())
    staff = user.role in ("teacher", "admin")
    names: dict[int, list] = {i: [] for i in ids}
    if staff:                       # only staff may see who booked; students only see counts
        for b, name in db.execute(select(MockTestBooking, User.name).join(User, User.id == MockTestBooking.user_id)
                                  .where(MockTestBooking.mock_test_id.in_(ids), MockTestBooking.status == "Confirmed")
                                  .order_by(MockTestBooking.booked_at)):
            names[b.mock_test_id].append({"booking_id": b.id, "user_id": b.user_id, "name": name})
    return [mock_out(m, counts.get(m.id, 0), mine.get(m.id), names[m.id] if staff else None) for m in mocks]


@router.get("")
def list_sessions(scope: Literal["upcoming", "past", "all"] = "upcoming", user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    now = now_local()
    future = or_(MockTest.test_date > now.date(), and_(MockTest.test_date == now.date(),
                                                       MockTest.start_time > now.time()))
    stmt = select(MockTest)
    if scope == "upcoming":
        stmt = stmt.where(future).order_by(MockTest.test_date, MockTest.start_time)
    elif scope == "past":
        stmt = stmt.where(~future).order_by(MockTest.test_date.desc(), MockTest.start_time.desc())
    else:
        stmt = stmt.order_by(MockTest.test_date, MockTest.start_time)
    return _build(db, list(db.scalars(stmt)), user)


# NOTE: static paths ("/bookings") are declared before "/{mock_id}" so they are not captured as an id.
@router.get("/bookings")
def my_bookings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(MockTestBooking).join(MockTest).where(MockTestBooking.user_id == user.id)
                      .order_by(MockTest.test_date.desc(), MockTest.start_time.desc(), MockTestBooking.id.desc())
                      ).unique()
    return [booking_out(b) for b in rows]


@router.delete("/bookings/{booking_id}")
def cancel(booking_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return booking_out(cancel_booking(db, user, booking_id))


@router.post("", status_code=201)
def create_session(body: MockTestIn, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    m = MockTest(test_date=body.date, start_time=body.time, capacity=body.capacity, created_by=user.id)
    db.add(m)
    activity.log(db, user.id, "mock_created", f"{user.name} created a mock test session on {body.date} at "
                                              f"{body.time.strftime('%H:%M')}")
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A session already exists at that date and time")
    return _build(db, [m], user)[0]


@router.get("/{mock_id}")
def get_session(mock_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = db.get(MockTest, mock_id)
    if m is None:
        raise HTTPException(404, "Mock test session not found")
    return _build(db, [m], user)[0]


@router.put("/{mock_id}")
def update_session(mock_id: int, body: MockTestIn, user: User = Depends(require_staff),
                   db: Session = Depends(get_db)):
    m = db.execute(select(MockTest).where(MockTest.id == mock_id).with_for_update()).scalar_one_or_none()
    if m is None:
        raise HTTPException(404, "Mock test session not found")
    if body.capacity < confirmed_count(db, mock_id):
        raise HTTPException(409, "Seats cannot be fewer than the number of confirmed bookings")
    m.test_date, m.start_time, m.capacity = body.date, body.time, body.capacity
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A session already exists at that date and time")
    return _build(db, [m], user)[0]


@router.delete("/{mock_id}", status_code=204)
def delete_session(mock_id: int, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    m = db.execute(select(MockTest).where(MockTest.id == mock_id).with_for_update()).scalar_one_or_none()
    if m is None:
        raise HTTPException(404, "Mock test session not found")
    if confirmed_count(db, mock_id) > 0:
        raise HTTPException(409, "This session has confirmed bookings. Cancel them first.")
    db.delete(m)
    db.commit()


@router.post("/{mock_id}/book", status_code=201)
def book(mock_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "student":
        raise HTTPException(403, "Only students can book mock tests")
    return booking_out(book_seat(db, user, mock_id))
