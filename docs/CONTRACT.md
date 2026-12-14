# PART 2: SHARED CONTRACT (identical in both READMEs)

**Rule for Claude Code and both humans:** do not rename a table, column, status value, endpoint or function in this part on your own. If a change is needed, change it in `docs/CONTRACT.md`, tell the other person, and commit it separately.

## 2.1 How merging works

There is **one GitHub repo, one backend, one database**. We do not build two projects and join them at the end. The two frontends never talk to each other. They only call the backend.

```
employer-web (A)  ──►  FastAPI backend  ◄──  phone-sim (B)
                          │      │
                   PostgreSQL   Sarvam AI (key stays in backend)
                   + PostGIS
```

## 2.2 Repo layout and ownership

```
kaam-line/
├── CLAUDE.md                  shared, Phase 0
├── docs/CONTRACT.md           shared (this Part 2)
├── docker-compose.yml         shared, Phase 0
├── .env.example               shared, Phase 0
├── db/schema.sql, seed.sql    shared, Phase 0
├── backend/
│   ├── requirements.txt       shared
│   ├── app/main.py            shared, includes every router in Phase 0
│   ├── app/core/              shared: config.py, db.py, auth.py, events.py
│   ├── app/models.py          shared
│   ├── app/routers/employer/  A
│   ├── app/routers/admin/     A
│   ├── app/routers/phone/     B
│   ├── app/services/matching.py, listing_check.py,
│   │               applications.py, complaints.py        A
│   ├── app/services/sms.py, templates.py, ivr.py,
│   │               sarvam.py, followup.py, shield.py     B
│   └── tests/                 test_a_*.py (A), test_b_*.py (B)
├── employer-web/              A
└── phone-sim/                 B
```

Work on branches `feat/employer` (A) and `feat/phone` (B). Merge to `main` at every milestone, not only at the end. Edit only your own files.

## 2.3 Environment (`.env.example`)

```
DATABASE_URL=postgresql+psycopg://kaam:kaam@127.0.0.1:5432/kaamline
JWT_SECRET=change-me
SARVAM_API_KEY=
SARVAM_STT_MODEL=saaras:v3
SARVAM_TTS_MODEL=bulbul:v3
SARVAM_LLM_MODEL=sarvam-105b
SPEECH_MODE=mock            # mock | sarvam  (use mock while developing to save credits)
KAAMLINE_NUMBER=18001800    # demo number, not a real line
SMS_SENDER_ID=VM-KAAMLN-S   # simulated; a real sender ID needs DLT registration
SIMULATOR_KEY=dev-sim-key
DEMO_MODE=true              # enables demo-only endpoints
VITE_API_URL=http://localhost:8000
CORS_ORIGINS=http://localhost:5173,http://localhost:5174   # added by A: comma-separated frontend origins
```

Never commit `.env`. The Sarvam key is never put in a frontend.

`docker-compose.yml` uses the `postgis/postgis:16-3.4` image with user, password `kaam` and database `kaamline`, and loads `schema.sql` then `seed.sql` on first start. For the demo, both can point `DATABASE_URL` at one hosted Postgres with PostGIS (for example Supabase's free tier; open it before judging, as idle free projects can be paused).

## 2.4 Conventions

- Phone numbers are stored as `+91XXXXXXXXXX`. Money is whole rupees per day. Times are stored in UTC and shown in IST.
- Languages: `hi-IN en-IN bn-IN ta-IN te-IN kn-IN ml-IN mr-IN gu-IN pa-IN od-IN`.
- Errors: `{"error": {"code": "JOB_CLOSED", "message": "..."}}`.
- Employer and admin routes use `Authorization: Bearer <JWT>`. Phone routes use header `X-Sim-Key`.
- Every agent action calls `log_event(db, agent, action, detail, job_id=None, worker_id=None)` from `core/events.py`.
- Schema changes: during the prototype, edit `schema.sql` and recreate the database (`docker compose down -v && docker compose up -d`).

## 2.5 Database (`db/schema.sql`)

```sql
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE pincodes (
  pincode   CHAR(6) PRIMARY KEY,
  village   TEXT NOT NULL,
  district  TEXT NOT NULL,
  state     TEXT NOT NULL,
  geo       GEOGRAPHY(Point,4326) NOT NULL
);

CREATE TABLE employers (
  id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  business_name TEXT NOT NULL,
  contact_name  TEXT NOT NULL,
  email         TEXT NOT NULL UNIQUE,
  phone         TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  udyam_or_gst  TEXT,
  role          TEXT NOT NULL DEFAULT 'employer' CHECK (role IN ('employer','admin')),
  verification  TEXT NOT NULL DEFAULT 'pending' CHECK (verification IN ('pending','verified','suspended')),
  trust_score   INT  NOT NULL DEFAULT 50 CHECK (trust_score BETWEEN 0 AND 100),
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE workers (
  id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  phone         TEXT NOT NULL UNIQUE CHECK (phone ~ '^\+91[6-9][0-9]{9}$'),
  name          TEXT,
  address_text  TEXT,
  pincode       CHAR(6) REFERENCES pincodes(pincode),
  language      TEXT NOT NULL DEFAULT 'hi-IN',
  categories    TEXT[] NOT NULL DEFAULT '{}',
  max_km        INT NOT NULL DEFAULT 10 CHECK (max_km > 0),
  min_daily_wage INT NOT NULL DEFAULT 0 CHECK (min_daily_wage >= 0),
  is_adult      BOOLEAN NOT NULL DEFAULT FALSE,
  safety_word   TEXT,
  iti_verified  BOOLEAN NOT NULL DEFAULT FALSE,
  status        TEXT NOT NULL DEFAULT 'registering' CHECK (status IN ('registering','active','paused','deleted')),
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE jobs (
  id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  employer_id    BIGINT NOT NULL REFERENCES employers(id),
  job_code       CHAR(4) NOT NULL UNIQUE CHECK (job_code ~ '^[0-9]{4}$'),
  title          TEXT NOT NULL,
  category       TEXT NOT NULL CHECK (category IN ('farm','construction','factory','shop','delivery','driving','electrical','plumbing','tailoring','domestic','other')),
  description    TEXT NOT NULL,
  daily_wage     INT NOT NULL CHECK (daily_wage > 0),
  pay_cycle      TEXT NOT NULL CHECK (pay_cycle IN ('daily','weekly','monthly')),
  hours_per_day  NUMERIC(3,1) NOT NULL CHECK (hours_per_day > 0 AND hours_per_day <= 12),
  days_per_week  INT NOT NULL CHECK (days_per_week BETWEEN 1 AND 6),
  start_date     DATE NOT NULL,
  end_date       DATE,
  apply_by       DATE,            -- last day workers can apply; must be before start_date
  place          TEXT,            -- the locality the employer picked inside the PIN code (shown in SMS)
  pay_unit       TEXT NOT NULL DEFAULT 'day' CHECK (pay_unit IN ('day','month')),
  monthly_salary INT,             -- set when pay_unit = 'month'; daily_wage then = salary per working day
  job_length     TEXT NOT NULL DEFAULT 'short' CHECK (job_length IN ('short','seasonal','long_term')),
  payment_method TEXT CHECK (payment_method IS NULL OR payment_method IN ('cash','upi','bank')),
  training_given BOOLEAN NOT NULL DEFAULT false,
  pf_esi         BOOLEAN NOT NULL DEFAULT false,
  openings       INT NOT NULL CHECK (openings > 0),
  pincode        CHAR(6) NOT NULL REFERENCES pincodes(pincode),
  benefits       TEXT[] NOT NULL DEFAULT '{}',
  status         TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','in_review','published','rejected','closed')),
  risk_score     INT NOT NULL DEFAULT 0 CHECK (risk_score BETWEEN 0 AND 100),
  risk_reasons   TEXT[] NOT NULL DEFAULT '{}',
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  published_at   TIMESTAMPTZ
);
CREATE INDEX ON jobs (employer_id);
CREATE INDEX ON jobs (status, category);

CREATE TABLE job_alerts (
  id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  job_id      BIGINT NOT NULL REFERENCES jobs(id),
  worker_id   BIGINT NOT NULL REFERENCES workers(id),
  distance_km NUMERIC(6,1) NOT NULL,
  match_reason TEXT NOT NULL,
  response    TEXT CHECK (response IN ('applied','declined')),
  sent_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (job_id, worker_id)
);

CREATE TABLE applications (
  id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  job_id       BIGINT NOT NULL REFERENCES jobs(id),
  worker_id    BIGINT NOT NULL REFERENCES workers(id),
  status       TEXT NOT NULL DEFAULT 'applied' CHECK (status IN ('applied','screening','hired','rejected','withdrawn','completed','left_early')),
  channel      TEXT NOT NULL CHECK (channel IN ('sms','call')),
  screening_at TIMESTAMPTZ,
  screening_place TEXT,
  agreed_daily_wage INT,
  agreed_monthly_salary INT,      -- monthly jobs: the agreed salary (agreed_daily_wage holds the per-day value)
  hired_at     TIMESTAMPTZ,
  ended_at     TIMESTAMPTZ,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (job_id, worker_id)
);

CREATE TABLE consent_log (
  id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  worker_id  BIGINT NOT NULL REFERENCES workers(id),
  job_id     BIGINT REFERENCES jobs(id),
  purpose    TEXT NOT NULL CHECK (purpose IN ('registration','share_with_employer','delete_data')),
  channel    TEXT NOT NULL CHECK (channel IN ('sms','call')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE messages (
  id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  phone       TEXT NOT NULL,
  direction   TEXT NOT NULL CHECK (direction IN ('in','out')),
  sender      TEXT NOT NULL,
  body        TEXT NOT NULL,
  language    TEXT,
  template    TEXT,
  job_id      BIGINT REFERENCES jobs(id),
  application_id BIGINT REFERENCES applications(id),
  read_at     TIMESTAMPTZ,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON messages (phone, created_at);

CREATE TABLE calls (
  id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  phone       TEXT NOT NULL,
  direction   TEXT NOT NULL CHECK (direction IN ('in','out')),
  purpose     TEXT NOT NULL CHECK (purpose IN ('register','menu','followup','scam_demo')),
  status      TEXT NOT NULL DEFAULT 'ringing' CHECK (status IN ('ringing','active','completed','missed','dropped')),
  step        TEXT NOT NULL DEFAULT 'start',
  context     JSONB NOT NULL DEFAULT '{}',
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  ended_at    TIMESTAMPTZ
);
CREATE INDEX ON calls (phone, status);

CREATE TABLE follow_ups (
  id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  application_id BIGINT NOT NULL REFERENCES applications(id),
  kind           TEXT NOT NULL CHECK (kind IN ('day3','day30','job_end')),
  outcome        TEXT CHECK (outcome IN ('all_good','paid_less','not_paid','unsafe','left','other')),
  note           TEXT,
  due_at         TIMESTAMPTZ NOT NULL,
  answered_at    TIMESTAMPTZ,
  UNIQUE (application_id, kind)
);

CREATE TABLE complaints (
  id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  application_id BIGINT NOT NULL REFERENCES applications(id),
  kind           TEXT NOT NULL CHECK (kind IN ('paid_less','not_paid','unsafe','asked_money','other')),
  note           TEXT,
  status         TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','resolved','dismissed')),
  employer_reply TEXT,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE fraud_reports (
  id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  worker_id       BIGINT NOT NULL REFERENCES workers(id),
  suspect_number  TEXT NOT NULL,
  note            TEXT,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (worker_id, suspect_number)
);

CREATE TABLE agent_events (
  id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  agent      TEXT NOT NULL CHECK (agent IN ('signup','listing_check','matching','consent','followup','fraud_shield')),
  action     TEXT NOT NULL,
  detail     JSONB NOT NULL DEFAULT '{}',
  job_id     BIGINT REFERENCES jobs(id),
  worker_id  BIGINT REFERENCES workers(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

## 2.6 Demo seed (`db/seed.sql`)

```sql
-- DEMO DATA ONLY. PIN codes 999001-999004 are made up. Replace with your district's real PINs and coordinates.
INSERT INTO pincodes (pincode, village, district, state, geo) VALUES
 ('999001','Rampur','Demo District','Demo State', ST_MakePoint(80.0000,26.0000)::geography),
 ('999002','Sitapur Khurd','Demo District','Demo State', ST_MakePoint(80.0500,26.0200)::geography),
 ('999003','Bazaar Town','Demo District','Demo State', ST_MakePoint(80.1500,26.0500)::geography),
 ('999004','Far Village','Demo District','Demo State', ST_MakePoint(80.8000,26.4000)::geography);
```

**Real PIN codes (added 2026-12-12).** Besides these four demo PINs, `reset_demo.py` and `load_pincodes.py` load
every Indian PIN code (19,238, with coordinates) from `backend/data/pincodes_in.tsv.gz`, built from GeoNames
(www.geonames.org, CC BY 4.0). `pincodes.village` is the best-known locality of the PIN code (110030 = Mehrauli).
Schema changes are applied by the files in `db/migrations/` (safe to run more than once); `reset_demo.py` and
`load_pincodes.py` run them.

Phase 0 also adds a Python script `backend/seed_demo.py` that creates: 1 admin, 2 verified employers, 6 workers across the 4 PINs, 4 published jobs and 1 obviously fake job ("pay ₹500 registration fee") that the listing check rejects. All names and numbers are invented.

## 2.7 Matching query (tested against the schema above)

```sql
SELECT w.id AS worker_id,
       round((ST_Distance(wp.geo, jp.geo)/1000)::numeric, 1) AS distance_km
FROM jobs j
JOIN pincodes jp ON jp.pincode = j.pincode
JOIN workers  w  ON w.status = 'active' AND w.is_adult
                AND j.category = ANY(w.categories)
                AND j.daily_wage >= w.min_daily_wage
JOIN pincodes wp ON wp.pincode = w.pincode
                AND ST_DWithin(wp.geo, jp.geo, w.max_km * 1000)
WHERE j.id = :job_id AND j.status = 'published'
  AND (j.apply_by IS NULL OR j.apply_by >= (now() AT TIME ZONE 'Asia/Kolkata')::date)
  AND NOT EXISTS (SELECT 1 FROM job_alerts a WHERE a.job_id = j.id AND a.worker_id = w.id)
ORDER BY distance_km
LIMIT 50;
```

**Last day to apply (2026-12-12).** After `apply_by` (India time) a job alerts nobody new, is left out of
`jobs_for_worker`, and `apply` raises `JOB_CLOSED`. Workers who already applied can still be invited, screened and hired.

Matching uses only distance, work type, expected wage and the 18+ flag. No gender, caste or religion is ever collected. `match_reason` is a plain sentence such as "5.5 km away, construction work, pays ₹500 (you asked ₹300+)".

## 2.8 Functions that cross the A/B boundary

Phase 0 creates all of these as stubs, so neither person waits for the other.

```python
# written by A, called by B
matching.alert_worker(db, worker_id) -> int                 # after registration: send open matching jobs
matching.jobs_for_worker(db, worker_id, limit=3) -> list    # voice menu "jobs near me"
applications.apply(db, worker_id, job_id, channel) -> Application   # writes consent_log, then application
applications.decline(db, worker_id, job_id) -> None
applications.confirm_screening(db, application_id) -> None
complaints.record_outcome(db, application_id, kind, outcome, note) -> None  # updates follow_ups, complaints, trust

# written by B, called by A
sms.send_sms(db, phone, template, lang, params, job_id=None, application_id=None) -> int
followup.on_hired(db, application_id) -> None               # schedules day3 and day30
followup.on_job_ended(db, application_id) -> None           # sends feedback SMS and rings the worker
```

`apply` raises `JOB_CLOSED` (also after the job's `apply_by` date), `NOT_ALERTED` or `ALREADY_APPLIED`.
- `jobs_for_worker` items also carry `trust_score` (the employer's, 0-100) and `apply_by` (ISO date or null), so the voice menu can say them.
- **Pay per month and job length (2026-12-13).** A job is paid per day or per month (`pay_unit`). For a monthly job
  `daily_wage` still holds the salary per working day (salary / (days_per_week x 52/12)), so every comparison works
  as before. `pay` is ready-made text in the way the employer offered it: "Rs 12000/month" or "Rs 500/day".
  **B: please use `{pay}` instead of "Rs {wage}/day" in `job_alert` and `hired_receipt`**, and say
  "long-term job" / "seasonal job" when `job_length` is `long_term` / `seasonal`, and "training given" when true.
  `jobs_for_worker` items also carry `pay_unit`, `monthly_salary`, `job_length`, `training_given`, `payment_method`.
  Follow-ups: for a monthly job, a check a few days after the first payday ("did you get your first month's pay?")
  is more useful than day 3.

**Added by A after Phase 0 (A1 to A7). Nothing above was renamed.**

```python
# written by A, also callable by B
complaints.file_complaint(db, application_id, kind, note=None) -> Complaint | None   # e.g. kind="asked_money"; None if already open
matching.alert_job(db, job_id) -> int        # used by A when a job is published; alerts up to 50 matching workers
listing_check.scan_text(text, language=None, *, use_llm=True) -> dict   # scam check for any text, e.g. a call transcript
```

`scan_text` returns `{"level": "safe" | "caution" | "danger", "score": 0-100, "flags": [...], "reasons": [...], "llm_used": bool}`.
- Use it after each Sarvam speech-to-text result: the scam-call demo, a job posted by phone, a problem reported by voice.
- `danger` means asking for money, an OTP or bank details, discrimination or under-18 work; `caution` means outside contact details (a phone number, WhatsApp, a link) or vague promises.
- **Warn the worker, never block the call**, for example by speaking "Kaam Line never asks for money. Press 0 to report this." on `danger`.
- It is pure: no database writes and no logging. B logs it, for example `log_event(db, "fraud_shield", "transcript_scanned", {"level": ..., "flags": ...})`.
- With `SARVAM_API_KEY` set it adds Sarvam's red flags (any Indian language), which takes about 2 to 4 s. Pass `use_llm=False` for an instant rules-only check (English and Hindi only).

- **Errors are raised as `ApiError`** (an `HTTPException` from `app/core/auth.py`). Read the code from `err.detail["error"]["code"]`.
- `apply` can also raise `WORKER_NOT_ACTIVE` (the worker is paused, registering or deleted).
- `record_outcome` and `file_complaint` raise `NOT_HIRED` unless the application is `hired`, `completed` or `left_early`, and `VALIDATION` for an unknown kind or outcome.
- `confirm_screening` raises `INVALID_STATUS` if there is no open screening invitation.
- `decline` is used for both `2` replies: "not interested" on a `job_alert`, and "I cannot" on a `screening_invite` (an application in `applied` or `screening` becomes `withdrawn`). Safe to call twice.
- **Commits:** `alert_worker`, `alert_job`, `apply`, `decline`, `confirm_screening`, `record_outcome` and `file_complaint` commit their own work. Do not wrap them in your own transaction.
- `record_outcome` creates the `follow_ups` row if it does not exist yet, so `on_hired` must **update** an existing `(application_id, kind)` row rather than insert a second one.
- A calls `send_sms` with these exact params: `job_alert` {job_code, title, wage, hours, days, village, km, trust, pay, pay_unit, monthly_salary, job_length, training_given}, `applied` {job_code, business}, `screening_invite` {business, date_time, place}, `hired_receipt` {business, wage, hours, pay_cycle, start_date, pay, pay_unit, monthly_salary, payment_method, job_length}, `rejected` {job_code}. `wage` is an int, `hours` and `km` are numbers, `date_time` is already formatted in IST (for example "11 Dec, 10:30 AM"). If `send_sms` raises, A logs it and the status change still stands.

## 2.9 SMS templates and reply rules

Replies are **digits only**, so they work on any keypad.

| template | params | what a reply means |
|---|---|---|
| `registered` | name | none |
| `job_alert` | job_code, title, wage, hours, days, village, km, trust (employer trust score 0-100; please show it, e.g. "Employer trust 80/100") | `1` apply, `2` not interested, `1 4821` apply to that job code |
| `job_choice` | count, lines, codes (added 2026-12-13 by A: jobs on the same days, one line each "1) Mason helper, Rampur 2 km, Rs 500/day, 6 days, code 4821", Hindi lines for every language except en-IN) | `1 <code>` applies to the chosen job |
| `scheme_info` | scheme, summary, where (added 2026-12-13 by A: a government scheme that fits the worker's work, from backend/data/schemes.json; no reply within an hour brings a `scheme_call`) | any reply counts as answered |
| `applied` | job_code, business | none |
| `screening_invite` | business, date_time, place | `1` I will come, `2` I cannot |
| `hired_receipt` | business, wage, hours, pay_cycle, start_date | none (this is the worker's proof of the promise) |
| `rejected` | job_code | none |
| `followup_check` | business, number | `1` all good, `2` there is a problem (we ring back) |
| `fraud_warning` | suspect_number | none |

- A bare digit acts on the **latest outbound message that accepts a reply**, within 7 days.
- `9` at any time pauses job alerts. `0` at any time means "report fraud" and we ring back.
- Every `job_alert` and `screening_invite` ends with the line "Kaam Line never asks for money."
- Keep messages short: Indian-script SMS holds far fewer characters per part (70) than English (160).

## 2.10 API

**Employer (A)**, prefix `/api/employer`

| method and path | purpose |
|---|---|
| `POST /signup`, `POST /login`, `GET /me` | account |
| `GET /pincodes?q=` | location picker |
| `POST /jobs`, `GET /jobs`, `GET /jobs/{id}`, `PATCH /jobs/{id}` | job posts |
| `POST /jobs/{id}/submit` | listing check, then publish and match; returns `status, risk_score, risk_reasons, alerts_sent` |
| `POST /jobs/{id}/close` | close job |
| `GET /applications?job_id=&status=` | applicants (only people who consented) |
| `POST /applications/{id}/screening` | `{screening_at, place}` |
| `POST /applications/{id}/hire` | `{agreed_daily_wage}`; cannot be below the posted wage |
| `POST /applications/{id}/reject`, `/end` | reject, or mark work finished |
| `GET /complaints`, `POST /complaints/{id}/reply` | respond to complaints |

Added by A: `POST /jobs/sms-preview` (the `job_alert` text for unsaved job fields). Job responses also carry `alerts_sent` and `funnel: {alerts, applied, screening, hired}`. `POST /jobs/{id}/close` rejects applicants still in `applied` or `screening` (each gets the `rejected` SMS) and returns `applicants_notified`. `GET /complaints` accepts `?status=` and never includes the worker's identity.

**Admin (A)**, prefix `/api/admin`: `GET /review-queue`, `POST /jobs/{id}/approve|reject`, `POST /employers/{id}/verify|suspend`, `POST /workers/{id}/iti-verify`, `GET /fraud-reports`, `GET /metrics`, `GET /agent-events?after=`

Added by A: `GET /complaints?status=`, `POST /complaints/{id}/resolve|dismiss`, `GET /employers?verification=`, `GET /workers?q=` (name or last phone digits). `POST /employers/{id}/verify` on a suspended employer restores them and reopens the jobs their suspension closed; it returns `jobs_reopened`. `GET /agent-events` without `after` returns the latest 50; each event has a plain `summary` sentence (first names only, never phone numbers).

**Error codes used by A's endpoints** (all in the shape from 2.4): `VALIDATION`, `UNAUTHORIZED`, `FORBIDDEN`, `NOT_FOUND`, `METHOD_NOT_ALLOWED`, `RATE_LIMITED`, `EMAIL_TAKEN`, `PHONE_TAKEN`, `INVALID_CREDENTIALS`, `EMPLOYER_SUSPENDED`, `JOB_NOT_FOUND`, `JOB_NOT_EDITABLE`, `JOB_NOT_DRAFT`, `JOB_NOT_OPEN`, `JOB_NOT_IN_REVIEW`, `JOB_CLOSED`, `APPLICATION_NOT_FOUND`, `INVALID_STATUS`, `WAGE_BELOW_POSTED`, `OPENINGS_FILLED`, `NOT_ALERTED`, `ALREADY_APPLIED`, `WORKER_NOT_ACTIVE`, `NOT_HIRED`, `COMPLAINT_NOT_FOUND`, `COMPLAINT_NOT_OPEN`, `EMPLOYER_NOT_FOUND`, `WORKER_NOT_FOUND`, `CODE_EXHAUSTED`, `TRUST_TOO_LOW` (trust score below 60: cannot create or publish jobs), `APPLY_BY_PASSED` (publishing a job whose last day to apply is over).

**One database, openings (2026-12-13).** Both websites use one API and one database. Applying never changes
`jobs.openings`; filled places are counted from hires (`matching.openings_left`) and the employer closes a job.
Workers see trust in words, not numbers: `job_alert` params carry `trust_note` (" भरोसेमंद मालिक।" etc.,
85+ very trusted, 70-84 trusted, below 70 being checked) and `jobs_for_worker` items carry `trust_words`.

**Job SMS replies and the reminder call (2026-12-14).** `job_alert` and `job_choice` ask the worker to reply
`CODE-01` (wants the job) or `CODE-02` (not interested); `job_choice` gets a `first_code` param for its example.
`job_alert` params `pay`, `hours` and `km` are now ready text ("25000 रुपये महीना", "8", "5.5"). An unanswered
`job_alert` gets a reminder call after 1 hour (`calls.step` `job_reminder`): it reads the job, 1 applies, 2 records
"not interested" and ends with thanks. On a call, `*` repeats the last question; no answer repeats it, then warns,
then ends the call (input form field `silence=true`). A role picked on the call is read back for 1/2 confirmation
(`work_role_confirm`).
**Listing check:** pay above the usual no longer adds points or sends a job to review; only pay far below it does.
**Call languages (2026-12-14):** the first menu offers four languages, each in its own language and voice:
1 Hindi, 2 English, 3 Punjabi (pa-IN), 4 Kannada (kn-IN). No "*" for more; Odia is no longer offered on calls.
`*` now repeats the menu like any other question. `sarvam.tts_joined` joins the four voices into one clip.
**Classic IVR guard:** at the spoken steps name, address, work, distance, daily_hours and menu_edit_*, a Kaam Line
question is answered and the step repeated; off-topic gets a fixed redirect, then a warning, then the call ends
(agent_events fraud_shield/call_ended_off_topic). The 2nd such ended call blocks the number for 7 days, the 3rd for
30 days, the 4th or more always (calls.step `blocked`). See app/services/ivr_guard.py.

**Trust score (2026-12-12).** Starts at 60, verified +20, each job finished "all good" +5, each open complaint -10 (paid less, unsafe) or -20 (not paid, asked for money). Below 60 an employer cannot post or publish jobs until an admin resolves or dismisses the complaints.

**Phone (B)**, prefix `/api/phone` (stands in for telephony and SMS provider webhooks)

| method and path | body | returns |
|---|---|---|
| `GET /{phone}/state` | | `{ringing_call, unread_count, registered}`; poll every 2 s |
| `GET /{phone}/messages` | | list of `{id, direction, sender, body, created_at}` |
| `POST /{phone}/messages` | `{body}` | the stored message and any reply |
| `POST /calls` | `{from, to}` | `{call_id, behaviour: "callback" or "connect" or "unknown_number"}` |
| `POST /calls/{id}/answer` | | a **Step** |
| `POST /calls/{id}/input` | multipart: `digit` or `audio` or `text` | the next **Step** |
| `POST /calls/{id}/hangup` | | `{status}` |
| `POST /demo/scam` (DEMO_MODE) | `{phone, type: "sms" or "call"}` | creates a fake scam attempt |
| `POST /demo/run-followups` (DEMO_MODE) | `{}` | treats all follow-ups as due now |

**Step** = `{call_id, step, prompt_text, audio_url, expect: "dtmf" | "speech" | "none", max_digits, max_seconds, transcript, ended}`

## 2.11 Statuses

```
job:          draft → published | in_review | rejected ;  in_review → published | rejected ;  published → closed
application:  applied → screening → hired → completed | left_early ;  applied|screening → rejected | withdrawn
```

Added by A: when an employer is suspended, `published` jobs become `closed` and `in_review` jobs become `rejected`. When an admin restores that employer, the jobs the suspension closed go `closed → published` again (only those, and only if not past their end date). This is the one exception to "published → closed" being final.

An employer sees the worker's name, village, distance and skills once the worker applies. The **phone number is shown only from `screening` onwards**.

## 2.12 Phase 0 (A does this once, before either of you builds features)

Paste into Claude Code in an empty repo:

> Read docs/CONTRACT.md. Create only the shared skeleton: folder layout from 2.2, CLAUDE.md (project summary plus the ownership rules), docker-compose.yml, .env.example, db/schema.sql and seed.sql exactly as written, backend core, models.py matching the schema, main.py including empty employer, admin and phone routers, every function in 2.8 as a stub that logs and returns a safe value, seed_demo.py, and a test that loads the schema and runs the matching query. Do not build features. Run everything and show me the output.

Push to GitHub. B clones it. Both are now working on the same database design.

## 2.13 Merge checklist (do this after every milestone)

1. `git pull origin main` into your branch, run all tests.
2. `docker compose down -v && docker compose up -d`, then `python backend/seed_demo.py`.
3. Run the end-to-end story below with both frontends open.
4. Search for leftover stubs: `grep -rn "STUB" backend/app`.

**End-to-end story (this is also the demo script)**

1. New number dials Kaam Line, the call cuts, Kaam Line rings back, the worker registers by voice, SMS arrives in their language.
2. Employer posts a job, the listing check passes, the matching worker gets an SMS.
3. Employer posts a "pay ₹500 to join" job, it is blocked with reasons.
4. Worker replies `1`, the applicant appears on the employer site.
5. Employer invites for screening, worker replies `1`, employer hires, worker gets the wage receipt SMS.
6. Employer marks work finished, worker gets the feedback SMS and call, reports "paid less".
7. The complaint appears for employer and admin, trust score drops.
8. Scam demo: a fake SMS and fake call ask for money, the fake cannot say the safety word, the worker reports it.
