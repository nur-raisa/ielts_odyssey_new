from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import IeltsPerformance, User

RECENT_N = 3
METRIC = ("Average overall band of each student's most recent 3 recorded results "
          "(ties: more results first, then name). Only active students with at least one result appear.")


def top_students(db: Session, limit: int = 5) -> list[dict]:
    rows = db.execute(select(IeltsPerformance.user_id, IeltsPerformance.overall, User.name)
                      .join(User, User.id == IeltsPerformance.user_id)
                      .where(User.role == "student", User.is_active.is_(True))
                      .order_by(IeltsPerformance.user_id, IeltsPerformance.test_date.desc(),
                                IeltsPerformance.id.desc())).all()
    per: dict[int, dict] = {}
    for uid, overall, name in rows:
        d = per.setdefault(uid, {"name": name, "recent": [], "all": 0, "best": 0.0})
        d["all"] += 1
        d["best"] = max(d["best"], float(overall))
        if len(d["recent"]) < RECENT_N:
            d["recent"].append(float(overall))
    board = [{"name": d["name"], "average_overall": round(sum(d["recent"]) / len(d["recent"]), 2),
              "best_overall": d["best"], "results_counted": len(d["recent"])} for d in per.values()]
    board.sort(key=lambda x: (-x["average_overall"], -x["results_counted"], x["name"]))
    for i, row in enumerate(board[:limit], 1):
        row["rank"] = i
    return board[:limit]
