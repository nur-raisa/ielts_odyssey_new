from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies.auth import require_student
from ..models import PlanTask, StudyPlan, User
from ..schemas.tracking import PlanGenerateIn, PlanUpdateIn, TaskUpdateIn
from ..services.plan import generate_plan
from ..services.serializers import plan_out, task_out
from ..utils.timeutil import now_local

router = APIRouter(prefix="/study-plans", tags=["Study Plans"])


def _own_plan(db: Session, user: User, plan_id: int) -> StudyPlan:
    p = db.get(StudyPlan, plan_id)
    if p is None or p.user_id != user.id:
        raise HTTPException(404, "Study plan not found")
    return p


@router.get("")
def list_plans(user: User = Depends(require_student), db: Session = Depends(get_db)):
    plans = db.scalars(select(StudyPlan).where(StudyPlan.user_id == user.id).order_by(StudyPlan.id.desc())).all()
    return [plan_out(p, with_tasks=False) for p in plans]


@router.get("/active")                 # declared before /{plan_id}
def active_plan(user: User = Depends(require_student), db: Session = Depends(get_db)):
    p = db.scalar(select(StudyPlan).where(StudyPlan.user_id == user.id, StudyPlan.status == "Active"))
    return plan_out(p) if p else None


@router.patch("/tasks/{task_id}")
def toggle_task(task_id: int, body: TaskUpdateIn, user: User = Depends(require_student),
                db: Session = Depends(get_db)):
    t = db.get(PlanTask, task_id)
    if t is None or t.plan.user_id != user.id:
        raise HTTPException(404, "Task not found")
    t.is_done = body.is_done
    t.completed_at = now_local() if body.is_done else None
    db.commit()
    return task_out(t, t.plan.start_date)


@router.post("", status_code=201)
def create_plan(body: PlanGenerateIn, user: User = Depends(require_student), db: Session = Depends(get_db)):
    plan = generate_plan(db, user, body.target_band, body.daily_study_hours, body.test_date)
    db.commit()
    db.refresh(plan)
    return plan_out(plan)


@router.get("/{plan_id}")
def get_plan(plan_id: int, user: User = Depends(require_student), db: Session = Depends(get_db)):
    return plan_out(_own_plan(db, user, plan_id))


@router.put("/{plan_id}")
def update_plan(plan_id: int, body: PlanUpdateIn, user: User = Depends(require_student),
                db: Session = Depends(get_db)):
    p = _own_plan(db, user, plan_id)
    if body.status == "Active":
        for other in db.scalars(select(StudyPlan).where(StudyPlan.user_id == user.id, StudyPlan.status == "Active",
                                                        StudyPlan.id != p.id)):
            other.status = "Archived"
        db.flush()
    p.status = body.status
    db.commit()
    return plan_out(p)
