from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies.auth import require_admin
from ..models import IeltsPerformance, MockTest, MockTestBooking, StudyResource, User, UserProfile
from ..schemas.admin import SettingsIn, StatusIn, UserCreate, UserUpdate
from ..services import activity
from ..services.serializers import user_out
from ..services.site import get_settings_dict, save_settings
from ..utils.bands import MODULES, MODULE_IDS
from ..utils.security import hash_password
from ..utils.timeutil import now_local

router = APIRouter(prefix="/admin", tags=["Admin"])


def _email_taken(db, email, exclude_id=None):
    stmt = select(User.id).where(User.email == email)
    if exclude_id:
        stmt = stmt.where(User.id != exclude_id)
    return db.scalar(stmt) is not None


@router.get("/users")
def list_users(role: Optional[str] = None, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    stmt = select(User).order_by(User.role, User.name)
    if role in ("student", "teacher", "admin"):
        stmt = stmt.where(User.role == role)
    return [user_out(u) for u in db.scalars(stmt)]


@router.post("/users", status_code=201)
def create_user(body: UserCreate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if _email_taken(db, body.email):
        raise HTTPException(409, "An account with this email already exists")
    u = User(name=body.name, email=body.email, password_hash=hash_password(body.password), role=body.role)
    if body.role == "student":
        u.profile = UserProfile()
    db.add(u)
    activity.log(db, admin.id, "user_created", f"{admin.name} created a {body.role} account for {body.name}")
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists")
    return user_out(u)


@router.put("/users/{user_id}")
def update_user(user_id: int, body: UserUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, "User not found")
    if body.email and body.email != u.email:
        if _email_taken(db, body.email, u.id):
            raise HTTPException(409, "An account with this email already exists")
        u.email = body.email
    if body.name:
        u.name = body.name
    if body.role and body.role != u.role:
        if u.id == admin.id:
            raise HTTPException(400, "You cannot change your own role")
        u.role = body.role
        if body.role == "student" and db.get(UserProfile, u.id) is None:
            db.add(UserProfile(user_id=u.id))
    if body.password:
        u.password_hash = hash_password(body.password)
    db.commit()
    return user_out(u)


@router.patch("/users/{user_id}/status")
def set_status(user_id: int, body: StatusIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, "User not found")
    if u.id == admin.id and not body.is_active:
        raise HTTPException(400, "You cannot deactivate your own account")
    u.is_active = body.is_active
    db.commit()
    return user_out(u)


@router.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, "User not found")
    if u.id == admin.id:
        raise HTTPException(400, "You cannot delete your own account")
    activity.log(db, admin.id, "user_deleted", f"{admin.name} deleted the account of {u.name}")
    db.delete(u)
    db.commit()


@router.get("/reports")
def reports(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    avg = db.execute(select(func.avg(IeltsPerformance.listening), func.avg(IeltsPerformance.reading),
                            func.avg(IeltsPerformance.writing), func.avg(IeltsPerformance.speaking))).one()
    res_counts = dict(db.execute(select(StudyResource.module_id, func.count()).group_by(StudyResource.module_id)).all())
    role_counts = dict(db.execute(select(User.role, func.count()).group_by(User.role)).all())
    now = now_local()
    future = (MockTest.test_date > now.date()) | ((MockTest.test_date == now.date()) & (MockTest.start_time > now.time()))
    seats = db.scalar(select(func.coalesce(func.sum(MockTest.capacity), 0)).where(future)) or 0
    booked = db.scalar(select(func.count()).select_from(MockTestBooking).join(MockTest)
                       .where(MockTestBooking.status == "Confirmed", future)) or 0
    return {
        "avg_band_by_module": [[m, round(float(avg[i]), 2) if avg[i] is not None else 0] for i, m in enumerate(MODULES)],
        "resources_by_module": [[m, res_counts.get(MODULE_IDS[m], 0)] for m in MODULES],
        "users_by_role": [[r, role_counts.get(r, 0)] for r in ("student", "teacher", "admin")],
        "mock_seats": [["Booked", int(booked)], ["Available", int(max(0, seats - booked))]],
    }


@router.get("/settings")
def get_settings(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return get_settings_dict(db)


@router.put("/settings")
def put_settings(body: SettingsIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    save_settings(db, body.site_name, body.support_email, body.allow_registration)
    db.commit()
    return get_settings_dict(db)
