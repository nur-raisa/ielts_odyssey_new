from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from ..config import settings


def now_local() -> datetime:
    """Current wall-clock time in the configured timezone, as a naive datetime (matches DATE/TIME columns)."""
    return datetime.now(ZoneInfo(settings.APP_TIMEZONE)).replace(tzinfo=None, microsecond=0)


def today_local() -> date:
    return now_local().date()


def hhmm(t: time) -> str:
    return t.strftime("%H:%M")
