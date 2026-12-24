from typing import Optional

from pydantic import BaseModel, Field

from .common import Email, Name, Password, Strict


class RegisterIn(Strict):
    name: Name
    email: Email
    password: Password


class LoginIn(Strict):
    identifier: str = Field(min_length=1, max_length=150)
    password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    username: Optional[str] = None
    role: str
    is_active: bool = True


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class PasswordChangeIn(Strict):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: Password
