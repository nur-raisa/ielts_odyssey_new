"""Create (or recreate!) the ielts_odyssey database from database/schema.sql.

    python -m app.scripts.init_db
WARNING: drops and recreates every table, so all existing data is lost.
"""
import re

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from ..config import PROJECT_DIR, settings


def main():
    sql = (PROJECT_DIR / "database" / "schema.sql").read_text(encoding="utf-8")
    sql = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--"))
    statements = [s.strip() for s in sql.split(";") if s.strip()]
    url = URL.create("mysql+pymysql", username=settings.DB_USER, password=settings.DB_PASSWORD,
                     host=settings.DB_HOST, port=settings.DB_PORT, query={"charset": "utf8mb4"})
    engine = create_engine(url)
    with engine.connect() as conn:
        for st in statements:
            conn.execute(text(st))
        conn.commit()
    print(f"Database schema created ({len(statements)} statements).")


if __name__ == "__main__":
    main()
