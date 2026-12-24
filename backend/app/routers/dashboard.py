from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies.auth import get_current_user, require_staff, require_student
from ..models import (ActivityLog, IeltsPerformance, MockTest, MockTestBooking, StudyPlan, StudyResource, User,
                      UserProfile, UserProgress)
from ..services import leaderboard as lb
from ..services.booking import booking_out
from ..services.plan import current_bands
from ..services.serializers import resource_out
from ..utils.bands import MODULES, MODULE_IDS, progress_percent
from ..utils.timeutil import now_local, today_local

router = APIRouter(tags=["Dashboard & Leaderboard"])


@router.get("/leaderboard")
def leaderboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # public-safe fields only: rank, display name, scores - never email or id
    return {"metric": lb.METRIC, "top": lb.top_students(db, 5)}


def module_progress(db: Session, user_id: int, profile: UserProfile | None) -> list[dict]:
    bands = current_bands(db, user_id, profile)
    has_data = db.scalar(select(func.count()).select_from(IeltsPerformance).where(IeltsPerformance.user_id == user_id)) \
        or (profile and any(getattr(profile, f"{m.lower()}_band") is not None for m in MODULES))
    target = profile.target_band if profile else None
    return [{"module": m, "band": bands[m] if has_data else None,
             "percent": progress_percent(bands[m], target) if has_data else 0} for m in MODULES]


@router.get("/dashboard")
def student_dashboard(user: User = Depends(require_student), db: Session = Depends(get_db)):
    profile = db.get(UserProfile, user.id)
    mods = module_progress(db, user.id, profile)
    overall = round(sum(m["percent"] for m in mods) / 4)
    now = now_local()
    nb = db.scalars(select(MockTestBooking).join(MockTest).where(
        MockTestBooking.user_id == user.id, MockTestBooking.status == "Confirmed",
        (MockTest.test_date > now.date()) | ((MockTest.test_date == now.date()) & (MockTest.start_time > now.time())))
        .order_by(MockTest.test_date, MockTest.start_time)).unique().all()
    plan = db.scalar(select(StudyPlan).where(StudyPlan.user_id == user.id, StudyPlan.status == "Active"))

    recent_ids = [r for r, _ in db.execute(select(UserProgress.resource_id, func.max(UserProgress.created_at).label("t"))
                                           .where(UserProgress.user_id == user.id).group_by(UserProgress.resource_id)
                                           .order_by(func.max(UserProgress.created_at).desc()).limit(3)).all()]
    recent = [db.get(StudyResource, i) for i in recent_ids]
    recommended = []
    if not recent:                       # nothing opened yet -> suggest resources for the weakest module
        weakest = min(mods, key=lambda m: m["percent"])["module"] if any(m["band"] for m in mods) else None
        stmt = select(StudyResource).order_by(StudyResource.id).limit(3)
        if weakest:
            stmt = select(StudyResource).where(StudyResource.module_id == MODULE_IDS[weakest]).limit(3)
        recommended = list(db.scalars(stmt).unique())
    acts = db.scalars(select(ActivityLog).where(ActivityLog.user_id == user.id)
                      .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc()).limit(6)).all()
    td = profile.test_date if profile else None
    return {
        "name": user.name,
        "target_band": float(profile.target_band) if profile and profile.target_band is not None else None,
        "test_date": td.isoformat() if td else None,
        "days_to_test": (td - today_local()).days if td and td >= today_local() else None,
        "overall_progress": overall, "modules": mods,
        "upcoming_booking": booking_out(nb[0]) if nb else None,
        "plan": {"id": plan.id, "done": sum(1 for t in plan.tasks if t.is_done), "total": len(plan.tasks)} if plan else None,
        "recent_resources": [resource_out(r) for r in recent if r],
        "recommended_resources": [resource_out(r) for r in recommended],
        "recent_activity": [{"message": a.message, "at": a.created_at.isoformat()} for a in acts],
        "leaderboard": lb.top_students(db, 5),
    }


@router.get("/staff/dashboard")
def staff_dashboard(user: User = Depends(require_staff), db: Session = Depends(get_db)):
    now = now_local()
    count = lambda role: db.scalar(select(func.count()).select_from(User).where(User.role == role)) or 0
    future = (MockTest.test_date > now.date()) | ((MockTest.test_date == now.date()) & (MockTest.start_time > now.time()))
    upcoming = db.scalar(select(func.count()).select_from(MockTest).where(future)) or 0
    booked = db.scalar(select(func.count()).select_from(MockTestBooking).join(MockTest)
                       .where(MockTestBooking.status == "Confirmed", future)) or 0
    stmt = select(ActivityLog, User.name, User.role).outerjoin(User, User.id == ActivityLog.user_id)
    if user.role == "teacher":
        stmt = stmt.where(User.role == "student")
    rows = db.execute(stmt.order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc()).limit(8)).all()
    return {"students": count("student"), "teachers": count("teacher"),
            "resources": db.scalar(select(func.count()).select_from(StudyResource)) or 0,
            "upcoming_mock_tests": upcoming, "booked_seats": booked,
            "recent_activity": [{"message": a.message, "at": a.created_at.isoformat()} for a, _, _ in rows]}
