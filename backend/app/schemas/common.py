import re
from typing import Annotated, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from ..utils.bands import valid_band

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _email(v: str) -> str:
    v = v.strip().lower()
    if not EMAIL_RE.match(v) or len(v) > 150:
        raise ValueError("Enter a valid email address")
    return v


def _band(v):
    if v is not None and not valid_band(v):
        raise ValueError("Band must be between 0 and 9 in steps of 0.5")
    return v


def _password(v: str) -> str:
    if len(v) < 8:
        raise ValueError("Password must be at least 8 characters")
    if len(v.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 bytes")
    return v


Email = Annotated[str, AfterValidator(_email)]
Band = Annotated[Optional[float], AfterValidator(_band)]
Password = Annotated[str, AfterValidator(_password)]
Name = Annotated[str, Field(min_length=1, max_length=100)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
