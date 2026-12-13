import datetime as dt

from tests.a_support import client, signup_token  # noqa: F401

TODAY_IST = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date()
TOMORROW = (TODAY_IST + dt.timedelta(days=1)).isoformat()
JOB = {"category": "construction", "title": "Mason helper", "description": "Help masons on a house build. Paid weekly.",
       "openings": 3, "daily_wage": 500, "pay_cycle": "weekly", "hours_per_day": 8, "days_per_week": 6,
       "start_date": TOMORROW, "end_date": None, "apply_by": TODAY_IST.isoformat(), "benefits": ["food"],
       "pincode": "999001"}


def two_employers(client):
    a = signup_token(client, "a@test.example", "9876543210")
    b = signup_token(client, "b@test.example", "9876543211")
    return a, b


def test_create_draft_and_read_back(client):
    h = signup_token(client)
    r = client.post("/api/employer/jobs", json=JOB, headers=h)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["status"] == "draft" and j["risk_score"] == 0 and len(j["job_code"]) == 4 and j["job_code"].isdigit()
    assert j["village"] == "Rampur" and j["benefits"] == ["food"]
    assert j["job_code"] in j["sms_preview"] and "Kaam Line never asks for money." in j["sms_preview"]
    assert client.get(f"/api/employer/jobs/{j['id']}", headers=h).json()["title"] == "Mason helper"
    assert [x["id"] for x in client.get("/api/employer/jobs", headers=h).json()] == [j["id"]]


def test_client_cannot_set_status_or_risk(client):
    h = signup_token(client)
    j = client.post("/api/employer/jobs", json={**JOB, "status": "published", "risk_score": 99, "employer_id": 1}, headers=h).json()
    assert j["status"] == "draft" and j["risk_score"] == 0


def test_employers_cannot_see_each_others_jobs(client):
    a, b = two_employers(client)
    job = client.post("/api/employer/jobs", json=JOB, headers=a).json()
    assert client.get("/api/employer/jobs", headers=b).json() == []
    for r in (client.get(f"/api/employer/jobs/{job['id']}", headers=b),
              client.patch(f"/api/employer/jobs/{job['id']}", json={"title": "Hijacked"}, headers=b)):
        assert r.status_code == 404 and r.json()["error"]["code"] == "JOB_NOT_FOUND"
    assert client.get(f"/api/employer/jobs/{job['id']}", headers=a).json()["title"] == "Mason helper"


def test_validation(client):
    h = signup_token(client)
    bad = [({"daily_wage": 0}, "wage"), ({"daily_wage": "abc"}, "wage"), ({"daily_wage": 12.5}, "wage"),
           ({"hours_per_day": 13}, "hours"), ({"days_per_week": 7}, "days"), ({"openings": 0}, "openings"),
           ({"category": "magic"}, "category"), ({"pay_cycle": "hourly"}, "pay"), ({"pincode": "123456"}, "pin"),
           ({"start_date": "2001-01-01"}, "past"), ({"start_date": "garbage"}, "date"),
           ({"end_date": "2000-01-01"}, "end"), ({"title": "ab"}, "title"), ({"benefits": ["gold"]}, "benefits"),
           ({"description": "short"}, "desc")]
    for change, label in bad:
        r = client.post("/api/employer/jobs", json={**JOB, **change}, headers=h)
        assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION", (label, r.text)
    r = client.post("/api/employer/jobs", json={"title": "Only a title"}, headers=h)
    assert r.status_code == 422 and "Missing required" in r.json()["error"]["message"]


def test_patch_only_while_draft(client, test_db):
    h = signup_token(client)
    j = client.post("/api/employer/jobs", json=JOB, headers=h).json()
    r = client.patch(f"/api/employer/jobs/{j['id']}", json={"daily_wage": 550, "title": "Senior mason helper"}, headers=h)
    assert r.status_code == 200 and r.json()["daily_wage"] == 550
    assert client.patch(f"/api/employer/jobs/{j['id']}", json={"daily_wage": -1}, headers=h).status_code == 422
    assert client.patch(f"/api/employer/jobs/{j['id']}", json={"end_date": "2000-01-01"}, headers=h).status_code == 422
    test_db.execute("UPDATE jobs SET status='published' WHERE id=%s", (j["id"],))
    r = client.patch(f"/api/employer/jobs/{j['id']}", json={"daily_wage": 600}, headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "JOB_NOT_EDITABLE"


def test_pincode_search(client):
    h = signup_token(client)
    get = lambda q: client.get("/api/employer/pincodes", params={"q": q}, headers=h).json()
    assert [p["pincode"] for p in get("9990")] == ["999001", "999002", "999003", "999004"]
    sitapur = get("sitapur")
    assert sitapur[0]["village"] == "Sitapur Khurd"                     # the demo PIN code comes first
    assert any(p["place"] == "Sitapur" and p["state"] == "Uttar Pradesh" for p in sitapur)   # then real India
    mehrauli = get("110030")
    assert mehrauli[0]["place"] == "Mehrauli" and {"Lado Sarai", "Ghitorni"} <= {p["place"] for p in mehrauli}
    assert all(p["pincode"] == "110030" and p["village"] == "Mehrauli" for p in mehrauli)
    assert get("%") == [] and get("zzz") == [] and get("11") == []
    assert {"lat", "lng"} <= set(get("999001")[0])
    assert client.get("/api/employer/pincodes").status_code == 401


def test_sms_preview_without_saving(client):
    h = signup_token(client)
    r = client.post("/api/employer/jobs/sms-preview", json=JOB, headers=h)
    assert r.status_code == 200
    sms = r.json()["sms_preview"]
    assert "Mason helper" in sms and "Rs 500 a day" in sms and "Rampur" in sms and "-01" in sms and "never asks for money" in sms
    assert "Employer being checked." in sms and "/100" not in sms
    assert client.get("/api/employer/jobs", headers=h).json() == []   # nothing was saved


def test_suspended_employer_cannot_post(client, test_db):
    h = signup_token(client)
    test_db.execute("UPDATE employers SET verification='suspended'")
    r = client.post("/api/employer/jobs", json=JOB, headers=h)
    assert r.status_code == 403 and r.json()["error"]["code"] == "EMPLOYER_SUSPENDED"
