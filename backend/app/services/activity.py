from sqlalchemy.orm import Session

from ..models import ActivityLog


def log(db: Session, user_id: int | None, action: str, message: str) -> None:
    """Append to the activity feed (caller commits, so it shares the caller's transaction)."""
    db.add(ActivityLog(user_id=user_id, action=action, message=message[:255]))
