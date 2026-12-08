"""Put the demo database back to a known starting state, so the demo runs the same way every time.

    python reset_demo.py --yes

Empties every table, reloads db/seed.sql (PIN codes) and runs seed_demo.py (start dates relative to today).
Refuses unless DEMO_MODE is true and the database is on this machine. ALL DATA IN THAT DATABASE IS DELETED.
"""
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.core.db import engine

ROOT = Path(__file__).resolve().parent.parent
TABLES = ["agent_events", "fraud_reports", "complaints", "follow_ups", "calls", "messages", "consent_log",
          "applications", "job_alerts", "jobs", "workers", "employers", "pincodes"]


def main(argv: list[str]) -> int:
    host = make_url(settings.DATABASE_URL).host or ""
    if not settings.DEMO_MODE:
        print("Refusing: DEMO_MODE is not true in .env.")
        return 2
    if host not in ("localhost", "127.0.0.1") and "--remote" not in argv:
        print(f"Refusing: the database is on '{host}', not this machine. Add --remote if you really mean it.")
        return 2
    if "--yes" not in argv:
        print("This deletes ALL data in the demo database. Run again with --yes to continue.")
        return 1
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {', '.join(TABLES)} RESTART IDENTITY CASCADE"))
        conn.exec_driver_sql((ROOT / "db" / "seed.sql").read_text(encoding="utf-8"))
    import seed_demo
    seed_demo.main()
    with engine.connect() as conn:
        counts = {t: conn.execute(text(f"SELECT count(*) FROM {t}")).scalar() for t in ("pincodes", "employers", "workers", "jobs")}
    print("Demo database reset:", ", ".join(f"{v} {k}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
