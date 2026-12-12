"""Demo data. All names and numbers are invented. Safe to run twice (skips if already seeded).

Run from backend/:  python seed_demo.py
Needs the database from `docker compose up -d` (schema.sql and seed.sql already loaded).
"""
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from app.core.auth import hash_password
from app.services.pay import per_day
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
        # Employers who hire rural youth come first: they are what testers should see first. DEMO DATA, invented.
        y1 = Employer(business_name="Annapurna Mart (demo)", contact_name="Meena Gupta", email="annapurna@demo.example",
                      phone="+919000000004", password_hash=pw, udyam_or_gst="UDYAM-XX-00-0000003", verification="verified", trust_score=80)
        y2 = Employer(business_name="Sundar Silai & Beauty (demo)", contact_name="Kavita Yadav", email="sundar@demo.example",
                      phone="+919000000005", password_hash=pw, udyam_or_gst="UDYAM-XX-00-0000004", verification="verified", trust_score=80)
        e1 = Employer(business_name="Sharma Builders (demo)", contact_name="Ramesh Sharma", email="sharma@demo.example",
                      phone="+919000000002", password_hash=pw, udyam_or_gst="UDYAM-XX-00-0000001", verification="verified", trust_score=80)
        e2 = Employer(business_name="Green Valley Farms (demo)", contact_name="Sunita Devi", email="greenvalley@demo.example",
                      phone="+919000000003", password_hash=pw, udyam_or_gst="UDYAM-XX-00-0000002", verification="verified", trust_score=80)
        db.add_all([admin, y1, y2, e1, e2])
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
            # Young first-job seekers (12th pass / ITI). They do not state a wage: they judge each offer.
            worker("+919100000007", "Pooja Kumari", "999002", ["shop", "tailoring", "other"], 15, 0),
            worker("+919100000008", "Rahul Verma", "999001", ["shop", "delivery"], 20, 0),
            worker("+919100000009", "Sneha Patel", "999003", ["other", "tailoring"], 20, 0, "en-IN"),
        ])

        today = date.today()

        def job(emp, code, title, cat, desc, wage, pin, openings, status="published", **kw):
            monthly = kw.get("monthly_salary")
            return Job(employer_id=emp.id, job_code=code, title=title, category=cat, description=desc,
                       daily_wage=per_day(monthly, 6) if monthly else wage,
                       pay_unit="month" if monthly else "day", monthly_salary=monthly,
                       job_length=kw.get("length", "short"), payment_method=kw.get("pay_by", "upi"),
                       training_given=kw.get("training", False), pf_esi=kw.get("pf_esi", False),
                       pay_cycle="monthly" if monthly else kw.get("pay_cycle", "weekly"), hours_per_day=kw.get("hours", 8), days_per_week=6,
                       start_date=today + timedelta(days=3), apply_by=today + timedelta(days=2), openings=openings, pincode=pin, benefits=kw.get("benefits", []),
                       status=status, risk_score=kw.get("risk", 0), risk_reasons=kw.get("reasons", []),
                       published_at=datetime.now(timezone.utc) if status == "published" else None)

        jobs = [
            # Youth jobs: steady pay by the month, training given, no experience needed.
            job(y1, "6101", "Shop assistant, freshers welcome", "shop",
                "Help customers and keep shelves in order at our grocery shop. We train you. 12th pass is enough.",
                None, "999001", 2, monthly_salary=11000, length="long_term", training=True, pay_by="bank"),
            job(y1, "6102", "Festival season delivery helper", "delivery",
                "Deliver grocery orders in Rampur on a bicycle we give you. For the festival season.",
                450, "999001", 3, length="seasonal", pay_by="upi", pay_cycle="weekly"),
            job(y2, "6201", "Beauty parlour helper, we train you", "other",
                "Learn threading, facial and mehendi while helping in our parlour. No experience needed.",
                None, "999002", 2, monthly_salary=8000, length="long_term", training=True, pay_by="upi"),
            job(y2, "6202", "Tailoring trainee", "tailoring",
                "Learn stitching on our machines and finish garments for the boutique. ITI or 10th pass welcome.",
                None, "999003", 2, monthly_salary=7500, length="long_term", training=True, pf_esi=True, pay_by="bank"),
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
        print(f"Seeded: 5 accounts (1 admin, 4 employers, 2 of them hiring youth), 9 workers (3 young first-job seekers), "
              f"{len(jobs)-1} published jobs, 1 rejected fake job.")
        print("Logins (DEMO DATA): annapurna@demo.example / sundar@demo.example / sharma@demo.example / "
              f"greenvalley@demo.example / admin@kaamline.demo, password {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
