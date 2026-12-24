from typing import Literal, Optional

from pydantic import Field, field_validator

from .common import Strict

ModuleName = Literal["Listening", "Reading", "Writing", "Speaking"]
ResType = Literal["Video", "Notes", "Study material", "Practice"]


def _url(v):
    if v is None or v == "":
        return None
    if not (v.startswith("http://") or v.startswith("https://")):
        raise ValueError("Link must start with http:// or https://")
    if len(v) > 500:
        raise ValueError("Link is too long")
    return v


class ResourceIn(Strict):
    title: str = Field(min_length=1, max_length=200)
    module: ModuleName
    type: ResType
    url: Optional[str] = None
    description: Optional[str] = Field(default=None, max_length=2000)

    _u = field_validator("url")(_url)


class PracticeTestIn(Strict):
    title: str = Field(min_length=1, max_length=200)
    module: ModuleName
    duration: int = Field(ge=1, le=600)
    url: Optional[str] = None

    _u = field_validator("url")(_url)


class BookmarkIn(Strict):
    resource_id: int


class ProgressIn(Strict):
    resource_id: int
    activity: Literal["View", "Download", "Complete"]
