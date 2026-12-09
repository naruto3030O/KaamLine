"""Phase 0: schema loads, seed loads, and the contract matching query behaves."""
from tests.conftest import matching_query


def _ids(conn, sql, *args):
    return conn.execute(sql, args).fetchall()


def test_schema_and_seed_loaded(test_db):
    assert test_db.execute("SELECT count(*) FROM pincodes").fetchone()[0] == 4
    tables = {r[0] for r in test_db.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")}
    assert {"employers", "workers", "jobs", "job_alerts", "applications", "consent_log", "messages",
            "calls", "follow_ups", "complaints", "fraud_reports", "agent_events", "pincodes"} <= tables


def test_matching_query(test_db):
    c = test_db
    c.execute("TRUNCATE employers, workers RESTART IDENTITY CASCADE")
    emp = c.execute("INSERT INTO employers (business_name,contact_name,email,phone,password_hash,verification) "
                    "VALUES ('T','T','t@t.example','+919999900001','x','verified') RETURNING id").fetchone()[0]
    job = c.execute("INSERT INTO jobs (employer_id,job_code,title,category,description,daily_wage,pay_cycle,hours_per_day,"
                    "days_per_week,start_date,openings,pincode,status) VALUES (%s,'0001','Mason','construction','d',500,"
                    "'weekly',8,6,current_date,3,'999001','published') RETURNING id", (emp,)).fetchone()[0]

    def w(phone, pin, cats, km, wage, adult=True, status="active"):
        return c.execute("INSERT INTO workers (phone,pincode,categories,max_km,min_daily_wage,is_adult,status) "
                         "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id", (phone, pin, cats, km, wage, adult, status)).fetchone()[0]

    near = w("+919200000001", "999002", ["construction"], 10, 300)     # ~6 km, ok
    w("+919200000002", "999004", ["construction"], 10, 300)            # too far
    w("+919200000003", "999002", ["farm"], 10, 300)                    # wrong work type
    w("+919200000004", "999002", ["construction"], 10, 600)            # wants more than 500
    w("+919200000005", "999002", ["construction"], 10, 300, adult=False)  # not adult
    w("+919200000006", "999002", ["construction"], 10, 300, status="paused")
    already = w("+919200000007", "999001", ["construction"], 10, 300)
    c.execute("INSERT INTO job_alerts (job_id,worker_id,distance_km,match_reason) VALUES (%s,%s,0,'x')", (job, already))

    rows = c.execute(matching_query().replace(":job_id", "%s"), (job,)).fetchall()
    assert [r[0] for r in rows] == [near]
    assert 4 < float(rows[0][1]) < 8   # about 6 km between the demo PINs
