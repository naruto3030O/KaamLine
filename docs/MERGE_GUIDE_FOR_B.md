# For B: merging the phone simulator with the employer side

> **Status (10 Dec):** B merged `feat/phone` into `main` first (pull request #1), so the order was reversed: A merged `main` into `feat/employer`, fixed one circular import on A's side, ran both test suites together (257 passed) and opened the pull request `feat/employer` → `main`. The checklist at the end still applies when we test together.

Hi! A's side (employer website, matching, listing check, admin) is finished and tested on the branch `feat/employer`. This guide gets your `feat/phone` work merged with it in about an hour. Follow it in order.

**The short version**
1. A merges `feat/employer` into `main` (step 1).
2. You merge `main` into your `feat/phone` and fix the few conflicts (steps 2 and 3).
3. You update `.env`, recreate the database, run the tests (steps 4 and 5).
4. You merge `feat/phone` into `main`, and we test together with `docs/TEST_PLAN.md` (step 6).

---

## Step 1. A merges `feat/employer` into `main` (A does this)

```bash
git checkout main && git pull
git merge --ff-only origin/feat/employer      # main only has Phase 0, so this is a clean fast-forward
git push origin main
```
Wait until A says it is done before step 2.

## Step 2. Merge `main` into your branch (you)

```bash
git checkout feat/phone
git add -A && git commit -m "WIP before merging main"     # only if you have uncommitted work
git fetch origin
git merge origin/main
```

## Step 3. Fix the conflicts (if any)

**Your own files will not conflict.** A never edited them: `backend/app/routers/phone/`, `backend/app/services/sms.py`, `templates.py`, `ivr.py`, `sarvam.py`, `followup.py`, `shield.py`, `backend/tests/test_b_*.py`, `phone-sim/`.

Conflicts can only happen in the **shared files below, if you also changed them**. A changed exactly these 7, and this is what to keep:

| Shared file | What A changed | If it conflicts |
|---|---|---|
| `backend/app/main.py` | Error handlers so **every** error is `{"error": {"code", "message"}}` (also bad input, unknown routes); CORS origins read from `settings.CORS_ORIGINS` instead of a fixed list | Keep A's version of the handlers and the CORS block, then add your own lines (for example extra routes) back. The three `include_router` lines stay. |
| `backend/app/core/config.py` | New setting `CORS_ORIGINS`; `DATABASE_URL` default uses `127.0.0.1` | Keep both: A's two lines and any settings you added. |
| `.env.example` | `DATABASE_URL` uses `127.0.0.1`; new line `CORS_ORIGINS=...` | Keep both. |
| `docker-compose.yml` | Database port bound to `127.0.0.1:5432:5432` (not open to the Wi-Fi) | Keep A's line. |
| `docs/CONTRACT.md` | **Only additions**, nothing renamed: section 2.8 (extra functions, error codes, which functions commit, the exact SMS params A sends, `scan_text`), 2.10 (new endpoints), 2.11 (one status exception), 2.3 (`CORS_ORIGINS`) | Keep both sides' additions. Please **read 2.8 and 2.10** even if there is no conflict. |
| `README.md` | Run steps for the website, demo reset, end-to-end test, Sarvam | Keep both; put your phone-sim steps in their own section. |
| `CLAUDE.md` | Points to `docs/README_A_Employer_Website.md` | Keep both. |

A did **not** change: `db/schema.sql`, `db/seed.sql`, `backend/app/models.py`, `backend/app/core/db.py`, `auth.py`, `events.py`, `backend/requirements.txt`, `backend/seed_demo.py`, `backend/tests/conftest.py`.

After fixing: `git add <files> && git commit` (Git writes the merge message).

## Step 4. Update your `.env` and the database

In your `.env`:
```
DATABASE_URL=postgresql+psycopg://kaam:kaam@127.0.0.1:5432/kaamline
CORS_ORIGINS=http://localhost:5173,http://localhost:5174
SARVAM_API_KEY=<the team key>
```
**Use `127.0.0.1`, not `localhost`.** On Windows, `localhost` tries IPv6 first and every database connection waits about 2 seconds (A's test suite went from 70 s to 7 minutes before this fix).

Then:
```bash
docker compose up -d                                   # recreates the database container for the new port line; your data stays
cd backend && .venv\Scripts\python reset_demo.py --yes # back to the demo starting data
```
**Expect:** `Demo database reset: 19242 pincodes, 5 employers, 9 workers, 9 jobs`

## Step 5. Run the tests

```bash
cd backend && .venv\Scripts\python -m pytest -q
```
**Expect:** all pass. A's tests are `test_a_*.py` (243 of them), yours are `test_b_*.py`, and 4 live Sarvam tests are skipped on purpose.

Then check that no stub is left:
```bash
grep -rn "STUB" backend/app          # Git Bash; expect no output once your services are real
```

Then A's browser test (it starts the servers itself if they are not running):
```bash
pip install -r e2e/requirements.txt && python -m playwright install chromium    # once, in the backend venv
cd .. && backend\.venv\Scripts\python e2e\run.py --runs 2                     # expect "1 passed" twice
```

**If your tests call A's listing check:** A's tests never call the real Sarvam API. If one of your tests reaches `listing_check.check_job` or `scan_text`, pass `use_llm=False` to `scan_text`, or replace `listing_check.llm_provider` with `lambda: None` in the test, so it does not spend credits or depend on the network.

## Step 6. Merge into `main`, then test together

```bash
git push origin feat/phone
git checkout main && git pull && git merge feat/phone && git push origin main
```
(or open a pull request on GitHub and A reviews it). Then we both follow **`docs/TEST_PLAN.md`** from section 0.

---

## What A's code expects from yours (contract section 2.8)

Tick these off while you test; they are the places where our two halves meet.

**You call A's functions:**
- [ ] After a worker finishes registering: `matching.alert_worker(db, worker_id)`. It sends up to 3 nearest open jobs and **commits itself**.
- [ ] Voice menu "jobs near me": `matching.jobs_for_worker(db, worker_id, limit=3)`. It returns a list of `{job_id, job_code, title, category, daily_wage, hours_per_day, days_per_week, village, distance_km}`.
- [ ] Reply `1` (or `1 4821`) to a job alert: `applications.apply(db, worker_id, job_id, channel)`. It writes the consent row first, then the application, in one transaction, and commits.
  - It raises `ApiError`; read `err.detail["error"]["code"]`. Codes: `JOB_CLOSED` ("this job is filled or closed"), `NOT_ALERTED`, `ALREADY_APPLIED`, `WORKER_NOT_ACTIVE`. Tell the worker in their language.
- [ ] Reply `2` to a job alert **or** to a screening invite: `applications.decline(db, worker_id, job_id)`. Safe to call twice.
- [ ] Reply `1` to a screening invite: `applications.confirm_screening(db, application_id)`. The employer then sees "Worker will come".
- [ ] A follow-up is answered: `complaints.record_outcome(db, application_id, kind, outcome, note)`.
  - kind: `day3`, `day30` or `job_end`. outcome: `all_good`, `paid_less`, `not_paid`, `unsafe`, `left` or `other`.
  - It refuses (`NOT_HIRED`) for someone who was never hired.
- [ ] A worker says they were asked for money: `complaints.file_complaint(db, application_id, "asked_money", note)`.
- [ ] After each speech-to-text result in a call: `listing_check.scan_text(text, language)`.
  - It returns `level`: `safe`, `caution` or `danger`. On `danger`, **warn** the worker ("Kaam Line never asks for money. Press 0 to report this."). **Never block the call.**
  - It writes nothing, so log it yourself: `log_event(db, "fraud_shield", "transcript_scanned", {...})`.

**A calls your functions:**
- [ ] `sms.send_sms(db, phone, template, lang, params, job_id=None, application_id=None) -> int`. It must **insert a `messages` row** and return its id. If it raises, A logs it and carries on.
  - The params A sends:
    - `job_alert`: {job_code, title, wage, hours, days, village, km}
    - `applied`: {job_code, business}
    - `screening_invite`: {business, date_time, place}. `date_time` is already formatted in India time, for example "11 Dec, 10:30 AM".
    - `hired_receipt`: {business, wage, hours, pay_cycle, start_date}
    - `rejected`: {job_code}
  - `wage` is an int; `hours` and `km` are numbers (for example `8.0`, `5.5`).
  - Every `job_alert` and `screening_invite` must end with "Kaam Line never asks for money."
- [ ] `followup.on_hired(db, application_id)`: schedule the `day3` and `day30` rows in `follow_ups`. If a row for that `(application_id, kind)` already exists (A creates one when an outcome arrives early), **update it, don't insert**, because that pair is unique.
- [ ] `followup.on_job_ended(db, application_id)`: send the `followup_check` SMS and ring the worker.

**Other things that save us a debugging session:**
- [ ] Your phone simulator runs on port **5174**. The API allows only the origins in `CORS_ORIGINS`.
- [ ] Every error your routes return uses the contract shape. Raise `ApiError(code, message, status)` from `app/core/auth.py`, and `main.py` does the rest.
- [ ] Log your agent actions with `log_event(db, agent, action, detail, job_id=..., worker_id=...)`. The agents are `signup`, `followup` and `fraud_shield`. They then appear in the admin "Live agent feed", which the jury sees. Avoid phone numbers in `detail`.
- [ ] Do not rename anything from the contract. If you need a change in a shared file or the contract, make it a separate commit and tell A.
- [ ] Never commit `.env`. The Sarvam key never goes into `phone-sim`.

## If something breaks

Send A (and Claude) the command you ran, the full error, and which step of this guide you were on. Most merge problems are one of: a shared file merged wrongly (step 3), `localhost` instead of `127.0.0.1` (step 4), or the database container not recreated (step 4).
