from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies.auth import get_current_user, require_staff
from ..models import PracticeTest, User
from ..schemas.content import PracticeTestIn
from ..services import activity
from ..services.serializers import test_out
from ..utils.bands import MODULE_IDS

router = APIRouter(prefix="/practice-tests", tags=["Practice Tests"])


@router.get("")
def list_tests(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [test_out(t) for t in db.scalars(select(PracticeTest).order_by(PracticeTest.module_id,
                                                                          PracticeTest.title)).unique()]


@router.post("", status_code=201)
def create_test(body: PracticeTestIn, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    t = PracticeTest(module_id=MODULE_IDS[body.module], title=body.title, duration_minutes=body.duration,
                     url=body.url, created_by=user.id)
    db.add(t)
    activity.log(db, user.id, "test_created", f"{user.name} added practice test '{body.title}'")
    db.commit()
    db.refresh(t)
    return test_out(t)


@router.put("/{test_id}")
def update_test(test_id: int, body: PracticeTestIn, user: User = Depends(require_staff),
                db: Session = Depends(get_db)):
    t = db.get(PracticeTest, test_id)
    if t is None:
        raise HTTPException(404, "Practice test not found")
    t.module_id, t.title, t.duration_minutes, t.url = MODULE_IDS[body.module], body.title, body.duration, body.url
    db.commit()
    db.refresh(t)
    return test_out(t)


@router.delete("/{test_id}", status_code=204)
def delete_test(test_id: int, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    t = db.get(PracticeTest, test_id)
    if t is None:
        raise HTTPException(404, "Practice test not found")
    db.delete(t)
    db.commit()
