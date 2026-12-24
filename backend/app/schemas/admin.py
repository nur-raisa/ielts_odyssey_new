from typing import Literal, Optional

from pydantic import Field

from .common import Email, Name, Password, Strict

Role = Literal["student", "teacher", "admin"]


class UserCreate(Strict):
    name: Name
    email: Email
    role: Role = "student"
    password: Password


class UserUpdate(Strict):
    name: Optional[Name] = None
    email: Optional[Email] = None
    role: Optional[Role] = None
    password: Optional[Password] = None


class StatusIn(Strict):
    is_active: bool


class SettingsIn(Strict):
    site_name: str = Field(min_length=1, max_length=100)
    support_email: Email
    allow_registration: bool
