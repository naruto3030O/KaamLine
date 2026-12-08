import re
import sys
from pathlib import Path

import psycopg
import pytest
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import settings  # noqa: E402

TEST_DB = "kaamline_test"


def _conninfo(dbname: str) -> str:
    u = make_url(settings.DATABASE_URL)
    return f"host={u.host} port={u.port or 5432} user={u.username} password={u.password} dbname={dbname}"


@pytest.fixture(scope="session")
def test_db():
    """Throwaway database built from db/schema.sql + db/seed.sql. Yields a psycopg connection."""
    try:
        admin = psycopg.connect(_conninfo("postgres"), autocommit=True)
    except psycopg.OperationalError as e:
        pytest.fail(f"Postgres not reachable (run `docker compose up -d`): {e}")
    admin.execute(f"DROP DATABASE IF EXISTS {TEST_DB}")
    admin.execute(f"CREATE DATABASE {TEST_DB}")
    conn = psycopg.connect(_conninfo(TEST_DB), autocommit=True)
    conn.execute((ROOT / "db" / "schema.sql").read_text(encoding="utf-8"))
    conn.execute((ROOT / "db" / "seed.sql").read_text(encoding="utf-8"))
    yield conn
    conn.close()
    admin.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
    admin.close()


def matching_query() -> str:
    """The exact SQL from docs/CONTRACT.md section 2.7."""
    text = (ROOT / "docs" / "CONTRACT.md").read_text(encoding="utf-8")
    m = re.search(r"```sql\n(SELECT w\.id AS worker_id.*?;)\n```", text, re.S)
    assert m, "matching query not found in CONTRACT.md"
    return m.group(1)
