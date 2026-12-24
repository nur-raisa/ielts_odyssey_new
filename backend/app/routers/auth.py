from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies.auth import get_current_user, get_token_payload
from ..models import RevokedToken, User, UserProfile
from ..schemas.auth import LoginIn, PasswordChangeIn, RegisterIn, TokenOut, UserOut
from ..services import activity
from ..services.serializers import user_out
from ..services.site import get_settings_dict
from ..utils.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _token_response(user: User) -> dict:
    token, _, _ = create_access_token(user.id, user.role)
    return {"access_token": token, "token_type": "bearer", "user": user_out(user)}


@router.post("/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if get_settings_dict(db)["allow_registration"] is not True:
        raise HTTPException(403, "New student registration is currently closed")
    if db.scalar(select(User.id).where(User.email == body.email)):
        raise HTTPException(409, "An account with this email already exists")
    user = User(name=body.name, email=body.email, password_hash=hash_password(body.password), role="student")
    user.profile = UserProfile()
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists")
    activity.log(db, user.id, "register", f"New student account created: {user.name}")
    db.commit()
    return _token_response(user)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    ident = body.identifier.strip().lower()
    user = db.scalar(select(User).where(or_(User.email == ident, User.username == ident)))
    # same message for unknown user and wrong password, so accounts cannot be enumerated
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Invalid credentials")
    if not user.is_active:
        raise HTTPException(403, "This account has been deactivated. Contact an administrator.")
    return _token_response(user)


@router.post("/logout")
def logout(payload: dict = Depends(get_token_payload), user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc).replace(tzinfo=None)
    db.merge(RevokedToken(jti=payload["jti"], expires_at=exp))
    db.execute(delete(RevokedToken).where(RevokedToken.expires_at < datetime.now(timezone.utc).replace(tzinfo=None)))
    db.commit()
    return {"message": "Logged out"}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user_out(user)


@router.put("/password")
def change_password(body: PasswordChangeIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    user.password_hash = hash_password(body.new_password)
    db.commit()
    return {"message": "Password updated"}
