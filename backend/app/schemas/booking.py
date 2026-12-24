from datetime import date, time

from pydantic import Field

from .common import Strict


class MockTestIn(Strict):
    date: date
    time: time
    capacity: int = Field(default=1, ge=1, le=500)
