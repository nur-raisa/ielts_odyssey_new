from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import SiteSetting

DEFAULTS = {"site_name": "IELTS Odyssey", "support_email": "support@ieltsodyssey.example", "allow_registration": "true"}


def get_settings_dict(db: Session) -> dict:
    rows = {s.setting_key: s.setting_value for s in db.scalars(select(SiteSetting))}
    merged = {**DEFAULTS, **rows}
    return {"site_name": merged["site_name"], "support_email": merged["support_email"],
            "allow_registration": merged["allow_registration"].lower() == "true"}


def save_settings(db: Session, site_name: str, support_email: str, allow_registration: bool) -> None:
    for k, v in (("site_name", site_name), ("support_email", support_email),
                 ("allow_registration", "true" if allow_registration else "false")):
        db.merge(SiteSetting(setting_key=k, setting_value=v))
