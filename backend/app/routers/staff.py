from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies.auth import require_staff
from ..models import IeltsPerformance, User, UserProfile
from ..routers.dashboard import module_progress
from ..services.serializers import perf_out

router = APIRouter(prefix="/students", tags=["Staff: Students"])


@router.get("")
def list_students(user: User = Depends(require_staff), db: Session = Depends(get_db)):
    """Student list + performance overview for teachers/admins. Contains email because staff are authorised;
    the public leaderboard never does."""
    out = []
    for s in db.scalars(select(User).where(User.role == "student").order_by(User.name)):
        prof = db.get(UserProfile, s.id)
        recs = db.scalars(select(IeltsPerformance).where(IeltsPerformance.user_id == s.id)
                          .order_by(IeltsPerformance.test_date.desc(), IeltsPerformance.id.desc())).all()
        mods = module_progress(db, s.id, prof)
        out.append({"id": s.id, "name": s.name, "email": s.email, "is_active": bool(s.is_active),
                    "target_band": float(prof.target_band) if prof and prof.target_band is not None else None,
                    "scores": [m["percent"] for m in mods], "bands": [m["band"] for m in mods],
                    "latest_overall": float(recs[0].overall) if recs else None, "attempts": len(recs)})
    return out


@router.get("/{student_id}/performance")
def student_performance(student_id: int, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    s = db.get(User, student_id)
    if s is None or s.role != "student":
        raise HTTPException(404, "Student not found")
    recs = db.scalars(select(IeltsPerformance).where(IeltsPerformance.user_id == s.id)
                      .order_by(IeltsPerformance.test_date.desc(), IeltsPerformance.id.desc())).all()
    return {"student": {"id": s.id, "name": s.name}, "results": [perf_out(r) for r in recs]}
