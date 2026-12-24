from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies.auth import require_student
from ..models import IeltsPerformance, User
from ..schemas.tracking import PerformanceIn
from ..services import activity
from ..services.serializers import perf_out
from ..utils.bands import ielts_overall

router = APIRouter(prefix="/performance", tags=["IELTS Performance"])


def _own(db: Session, user: User, pid: int) -> IeltsPerformance:
    p = db.get(IeltsPerformance, pid)
    if p is None or p.user_id != user.id:
        raise HTTPException(404, "Result not found")
    return p


def _apply(p: IeltsPerformance, body: PerformanceIn):
    p.test_date, p.attempt_type, p.remarks = body.test_date, body.attempt_type, body.remarks or None
    p.listening, p.reading, p.writing, p.speaking = body.listening, body.reading, body.writing, body.speaking
    p.overall = ielts_overall(body.listening, body.reading, body.writing, body.speaking)   # always computed


@router.get("")
def list_results(user: User = Depends(require_student), db: Session = Depends(get_db)):
    rows = db.scalars(select(IeltsPerformance).where(IeltsPerformance.user_id == user.id)
                      .order_by(IeltsPerformance.test_date.desc(), IeltsPerformance.id.desc())).all()
    out = [perf_out(r) for r in rows]
    summary = None
    if rows:
        chrono = sorted(rows, key=lambda r: (r.test_date, r.id))
        summary = {"attempts": len(rows), "latest_overall": float(chrono[-1].overall),
                   "best_overall": float(max(r.overall for r in rows)),
                   "change_since_first": float(chrono[-1].overall - chrono[0].overall)}
    return {"results": out, "summary": summary}


@router.post("", status_code=201)
def add_result(body: PerformanceIn, user: User = Depends(require_student), db: Session = Depends(get_db)):
    p = IeltsPerformance(user_id=user.id)
    _apply(p, body)
    db.add(p)
    activity.log(db, user.id, "performance_added",
                 f"{user.name} recorded a {body.attempt_type.lower()} result (overall {float(p.overall):g})")
    db.commit()
    db.refresh(p)
    return perf_out(p)


@router.put("/{pid}")
def update_result(pid: int, body: PerformanceIn, user: User = Depends(require_student),
                  db: Session = Depends(get_db)):
    p = _own(db, user, pid)
    _apply(p, body)
    db.commit()
    db.refresh(p)
    return perf_out(p)


@router.delete("/{pid}", status_code=204)
def delete_result(pid: int, user: User = Depends(require_student), db: Session = Depends(get_db)):
    p = _own(db, user, pid)
    db.delete(p)
    db.commit()
