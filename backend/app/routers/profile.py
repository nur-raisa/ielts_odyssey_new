from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies.auth import get_current_user
from ..models import User, UserProfile
from ..schemas.profile import ProfileUpdate
from ..services.serializers import profile_out

router = APIRouter(prefix="/profile", tags=["Profile"])


def _get_profile(db: Session, user: User) -> UserProfile | None:
    if user.role != "student":
        return None
    p = db.get(UserProfile, user.id)
    if p is None:
        p = UserProfile(user_id=user.id)
        db.add(p)
        db.flush()
    return p


@router.get("")
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return profile_out(user, _get_profile(db, user))


@router.put("")
def update_profile(body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = body.model_dump(exclude_unset=True)
    if "name" in data and data["name"]:
        user.name = data.pop("name")
    data.pop("name", None)
    if "email" in data:
        email = data.pop("email")
        if email and email != user.email:
            if db.scalar(select(User.id).where(User.email == email, User.id != user.id)):
                raise HTTPException(409, "That email is already used by another account")
            user.email = email
    p = _get_profile(db, user)
    if p is not None:
        for k, v in data.items():
            if isinstance(v, float):
                v = Decimal(str(v))
            setattr(p, k, v)
        if p.has_previous_ielts is False:
            p.previous_overall = None
        elif p.has_previous_ielts and p.previous_overall is None and "previous_overall" in data:
            pass
    db.commit()
    return profile_out(user, p)
