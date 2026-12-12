"""Demo data. All names and numbers are invented. Safe to run twice (skips if already seeded).

Run from backend/:  python seed_demo.py
Needs the database from `docker compose up -d` (schema.sql and seed.sql already loaded).
"""
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from app.core.auth import hash_password
from app.core.db import SessionLocal
from app.core.events import log_event
from app.models import Employer, Job, Pincode, Worker

DEMO_PASSWORD = "demo1234"


def main() -> None:
    with SessionLocal() as db:
        if db.scalar(select(Pincode).limit(1)) is None:
            raise SystemExit("pincodes empty: db/seed.sql was not loaded. Run: docker compose down -v && docker compose up -d")
        if db.scalar(select(Employer).where(Employer.email == "admin@kaamline.demo")):
            print("Already seeded, nothing to do.")
            return

        pw = hash_password(DEMO_PASSWORD)
        admin = Employer(business_name="Kaam Line Admin", contact_name="Demo Admin", email="admin@kaamline.demo",
                         phone="+919000000001", password_hash=pw, role="admin", verification="verified", trust_score=100)
        e1 = Employer(business_name="Sharma Builders (demo)", contact_name="Ramesh Sharma", email="sharma@demo.example",
                      phone="+919000000002", password_hash=pw, udyam_or_gst="UDYAM-XX-00-0000001", verification="verified", trust_score=80)
        e2 = Employer(business_name="Green Valley Farms (demo)", contact_name="Sunita Devi", email="greenvalley@demo.example",
                      phone="+919000000003", password_hash=pw, udyam_or_gst="UDYAM-XX-00-0000002", verification="verified", trust_score=80)
        db.add_all([admin, e1, e2])
        db.flush()

        def worker(phone, name, pin, cats, km, wage, lang="hi-IN"):
            return Worker(phone=phone, name=name, pincode=pin, address_text=f"Near temple, PIN {pin}", language=lang,
                          categories=cats, max_km=km, min_daily_wage=wage, is_adult=True, status="active")

        db.add_all([
            worker("+919100000001", "Asha Kumari", "999001", ["construction", "farm"], 10, 300),
            worker("+919100000002", "Bablu Yadav", "999001", ["construction"], 20, 400),
            worker("+919100000003", "Chandni Devi", "999002", ["farm", "domestic"], 10, 250),
            worker("+919100000004", "Deepak Verma", "999002", ["electrical", "construction"], 15, 350),
            worker("+919100000005", "Farhan Ali", "999003", ["factory", "tailoring"], 25, 300, "en-IN"),
            worker("+919100000006", "Geeta Rani", "999004", ["farm"], 10, 200),
        ])

        today = date.today()

        def job(emp, code, title, cat, desc, wage, pin, openings, status="published", **kw):
            return Job(employer_id=emp.id, job_code=code, title=title, category=cat, description=desc, daily_wage=wage,
                       pay_cycle=kw.get("pay_cycle", "weekly"), hours_per_day=kw.get("hours", 8), days_per_week=6,
                       start_date=today + timedelta(days=3), apply_by=today + timedelta(days=2), openings=openings, pincode=pin, benefits=kw.get("benefits", []),
                       status=status, risk_score=kw.get("risk", 0), risk_reasons=kw.get("reasons", []),
                       published_at=datetime.now(timezone.utc) if status == "published" else None)

        jobs = [
            job(e1, "4821", "Mason helper", "construction", "Help masons on a house build. Bricks, cement mixing. Paid weekly.", 500, "999001", 4, benefits=["food"]),
            job(e1, "4822", "Site labourer", "construction", "Loading and carrying at a building site near Bazaar Town.", 450, "999003", 6),
            job(e2, "5310", "Wheat harvest hands", "farm", "Harvesting wheat for two weeks. Tea and lunch provided.", 350, "999002", 8, benefits=["food"], pay_cycle="daily"),
            job(e2, "5311", "Tailoring unit helper", "tailoring", "Stitching and finishing at a small unit. Training given.", 400, "999003", 2),
            # Listing check (milestone A3) is not built yet, so this row is pre-set to what the check must produce.
            job(e2, "9999", "Easy job, pay Rs 500 registration fee", "other",
                "Pay ₹500 registration fee to join. WhatsApp me for work from home, easy money.", 2000, "999004", 50,
                status="rejected", risk=100, reasons=["asks the worker for money (+70)", "WhatsApp contact (+30)", "vague promise"]),
        ]
        db.add_all(jobs)
        db.flush()
        log_event(db, "listing_check", "seeded_demo_rejection", {"job_code": "9999", "note": "DEMO DATA"}, job_id=jobs[-1].id)
        db.commit()
        print(f"Seeded: 3 accounts (1 admin, 2 employers), 6 workers, {len(jobs)-1} published jobs, 1 rejected fake job.")
        print(f"Logins (DEMO DATA): admin@kaamline.demo / sharma@demo.example / greenvalley@demo.example, password {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
