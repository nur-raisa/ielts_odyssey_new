from datetime import date
from typing import Literal, Optional

from pydantic import Field, field_validator

from .common import Band, Strict


class PerformanceIn(Strict):
    test_date: date
    listening: float
    reading: float
    writing: float
    speaking: float
    attempt_type: Literal["Mock", "Official"] = "Mock"
    remarks: Optional[str] = Field(default=None, max_length=500)

    @field_validator("listening", "reading", "writing", "speaking")
    @classmethod
    def _b(cls, v):
        from .common import _band
        _band(v)
        return v

    @field_validator("test_date")
    @classmethod
    def _d(cls, v):
        from ..utils.timeutil import today_local
        if v > today_local():
            raise ValueError("Test date cannot be in the future")
        return v


class PlanGenerateIn(Strict):
    target_band: Band = None
    daily_study_hours: Optional[float] = Field(default=None, ge=0.5, le=16)
    test_date: Optional[date] = None


class PlanUpdateIn(Strict):
    status: Literal["Active", "Completed", "Archived"]


class TaskUpdateIn(Strict):
    is_done: bool
