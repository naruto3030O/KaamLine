"""Impact metrics for the admin page (same as our deck). Every number comes from the database.

When there is not enough data, a metric says so (value None plus a note) instead of inventing a number.
"""
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings

RETENTION_DAYS = 90
RETENTION_MIN_SAMPLE = 5          # fewer eligible hires than this: "not enough data yet"


def _one(db: Session, sql: str, **params):
    return db.execute(text(sql), params).mappings().one()


def median_days_to_hire(db: Session) -> dict:
    r = _one(db, """
        SELECT count(*) AS n,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM (a.hired_at - j.published_at)) / 86400) AS median
        FROM applications a JOIN jobs j ON j.id = a.job_id
        WHERE a.hired_at IS NOT NULL AND j.published_at IS NOT NULL""")
    if r["n"] == 0:
        return {"value": None, "n": 0, "note": "Not enough data yet: no one has been hired."}
    return {"value": round(float(r["median"]), 1), "n": r["n"], "note": f"Based on {r['n']} hire(s)."}


def retention_3_months(db: Session) -> dict:
    """Of hires made at least 90 days ago, the share who did not leave early within those 90 days."""
    r = _one(db, f"""
        SELECT count(*) AS n,
               count(*) FILTER (WHERE NOT (a.status = 'left_early' AND a.ended_at < a.hired_at + interval '{RETENTION_DAYS} days'))
                 AS retained
        FROM applications a
        WHERE a.hired_at IS NOT NULL AND a.hired_at <= now() - interval '{RETENTION_DAYS} days'""")
    if r["n"] < RETENTION_MIN_SAMPLE:
        return {"value": None, "n": r["n"],
                "note": f"Not enough data yet: {r['n']} hire(s) are 3 months old; we need at least {RETENTION_MIN_SAMPLE}."}
    return {"value": round(100 * r["retained"] / r["n"]), "n": r["n"], "note": f"Based on {r['n']} hires."}


def fake_listings_blocked(db: Session) -> dict:
    """Jobs that ended up rejected: by the listing check or by an admin after review.
    Jobs rejected only because their employer was suspended are not fake listings, so they are left out."""
    r = _one(db, """
        SELECT count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM unnest(risk_reasons) x WHERE x LIKE 'Rejected by Kaam Line admin%')) AS by_check,
               count(*) FILTER (WHERE EXISTS (SELECT 1 FROM unnest(risk_reasons) x WHERE x LIKE 'Rejected by Kaam Line admin%')) AS by_admin
        FROM jobs
        WHERE status = 'rejected' AND NOT ('Employer account suspended.' = ANY(risk_reasons))""")
    total = r["by_check"] + r["by_admin"]
    return {"value": total, "n": total,
            "note": f"{r['by_check']} blocked by the listing check, {r['by_admin']} rejected by an admin after review."}


def full_pay_share(db: Session) -> dict:
    """Of follow-ups that answered the pay question, the share that said 'all good' (paid in full)."""
    r = _one(db, """
        SELECT count(*) AS n, count(*) FILTER (WHERE outcome = 'all_good') AS full
        FROM follow_ups WHERE outcome IN ('all_good', 'paid_less', 'not_paid')""")
    if r["n"] == 0:
        return {"value": None, "n": 0, "note": "Not enough data yet: no follow-up has been answered."}
    return {"value": round(100 * r["full"] / r["n"]), "n": r["n"], "note": f"Based on {r['n']} answered follow-up(s)."}


def includes_demo_data(db: Session) -> bool:
    seeded = db.execute(text("SELECT EXISTS (SELECT 1 FROM employers WHERE email LIKE '%@demo.example' "
                             "OR email LIKE '%@kaamline.demo')")).scalar()
    return bool(settings.DEMO_MODE or seeded)


def all_metrics(db: Session) -> dict:
    counts = _one(db, """
        SELECT (SELECT count(*) FROM workers WHERE status = 'active') AS workers_active,
               (SELECT count(*) FROM employers WHERE role = 'employer') AS employers,
               (SELECT count(*) FROM employers WHERE role = 'employer' AND verification = 'pending') AS employers_pending,
               (SELECT count(*) FROM employers WHERE verification = 'suspended') AS employers_suspended,
               (SELECT count(*) FROM jobs WHERE status = 'published') AS jobs_open,
               (SELECT count(*) FROM jobs WHERE status = 'in_review') AS jobs_in_review,
               (SELECT count(*) FROM job_alerts) AS alerts_sent,
               (SELECT count(*) FROM applications) AS applications,
               (SELECT count(*) FROM applications WHERE hired_at IS NOT NULL) AS hires,
               (SELECT count(*) FROM complaints WHERE status = 'open') AS complaints_open,
               (SELECT count(*) FROM fraud_reports) AS fraud_reports""")
    decisions = db.execute(text("SELECT action, count(*) AS n FROM agent_events WHERE agent = 'listing_check' "
                                "AND action IN ('publish', 'review', 'reject') GROUP BY action")).mappings().all()
    return {
        "demo_data": includes_demo_data(db),
        "headline": {
            "median_days_to_hire": median_days_to_hire(db),
            "retention_3_months_pct": retention_3_months(db),
            "fake_listings_blocked": fake_listings_blocked(db),
            "full_pay_pct": full_pay_share(db),
        },
        "counts": dict(counts),
        "listing_check_decisions": {d: 0 for d in ("publish", "review", "reject")} | {r["action"]: r["n"] for r in decisions},
    }
