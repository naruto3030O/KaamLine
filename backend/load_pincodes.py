"""Bring an existing database up to date WITHOUT deleting anything: apply db/migrations and add every
Indian PIN code (backend/data, from GeoNames). Use it on the live database before deploying new code.

    python load_pincodes.py                 # local database
    python load_pincodes.py --remote        # DATABASE_URL points somewhere else (for example Supabase)
"""
import sys

from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.core.db import engine
from app.services import pincode_places
from reset_demo import apply_migrations


def main(argv: list[str]) -> int:
    host = make_url(settings.DATABASE_URL).host or ""
    if host not in ("localhost", "127.0.0.1") and "--remote" not in argv:
        print(f"The database is on '{host}', not this machine. Add --remote if you mean it.")
        return 2
    with engine.begin() as conn:
        apply_migrations(conn)
        before = conn.execute(text("SELECT count(*) FROM pincodes")).scalar()
        pincode_places.load_into_db(conn)
        after = conn.execute(text("SELECT count(*) FROM pincodes")).scalar()
    print(f"Migrations applied. PIN codes: {before} before, {after} now.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
