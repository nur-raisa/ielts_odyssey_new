from datetime import date
from typing import Literal, Optional

from pydantic import Field, model_validator

from .common import Band, Email, Name, Strict


class ProfileUpdate(Strict):
    name: Optional[Name] = None
    email: Optional[Email] = None
    has_previous_ielts: Optional[bool] = None
    previous_overall: Band = None
    listening_band: Band = None
    reading_band: Band = None
    writing_band: Band = None
    speaking_band: Band = None
    target_band: Band = None
    test_date: Optional[date] = None
    prep_level: Optional[Literal["Beginner", "Intermediate", "Upper-Intermediate", "Advanced"]] = None
    daily_study_hours: Optional[float] = Field(default=None, ge=0.5, le=16)

    @model_validator(mode="after")
    def _check(self):
        if self.target_band is not None and self.target_band < 4.0:
            raise ValueError("Target band must be at least 4.0")
        return self
