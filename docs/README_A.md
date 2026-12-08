# Kaam Line: README A (Employer website, matching, listing check, admin)

**Owner:** Sanjay (called **A** below). Teammate on the phone simulator is **B**.
**Team:** eldenlords, problem 8.2, Agentic AI.

# PART 1: YOUR WORK

## 1.1 How to use this file with Claude Code

1. Create the repo `kaam-line`. Save this whole file as `docs/README_A.md`, and copy Part 2 into `docs/CONTRACT.md`.
2. Run Phase 0 (section 2.12). Check it works, commit, push.
3. Build one milestone at a time. Paste the milestone prompt, review, run, commit.
4. Start each session with: *"Read CLAUDE.md, docs/CONTRACT.md and docs/README_A.md. I am A. Only edit A-owned files."*

## 1.2 What Kaam Line is

A free job line for rural youth that works on any phone. Workers register by voice in their own language. Employers post jobs on a website. Checked jobs reach matching workers by SMS. A worker's details go to an employer only after the worker presses 1. Follow-ups catch unpaid wages. Workers never pay.

## 1.3 Your tech stack

| layer | choice |
|---|---|
| Web app | React + Vite + TypeScript |
| UI | Tailwind CSS + shadcn/ui, lucide icons |
| Data and forms | TanStack Query, React Router, React Hook Form + Zod |
| Map | Leaflet with OpenStreetMap tiles (show attribution) |
| Charts | Recharts |
| Backend | Python 3.11+, FastAPI, SQLAlchemy 2, psycopg 3, Pydantic 2 |
| Database | PostgreSQL 16 + PostGIS |
| Auth | JWT, passwords hashed with bcrypt |
| Agents | Plain Python services, with Lyzr behind an adapter for the listing check |
| Tests | pytest, Playwright for one happy path |

**About Lyzr:** our deck says "AI agents on Lyzr". Wire at least the listing check through Lyzr so that claim is true. Lyzr has a free tier, but its pages state different credit amounts, so check your dashboard. Keep the local rule-based version as the fallback.

## 1.4 Run it

```bash
cp .env.example .env
docker compose up -d
cd backend && python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt && python seed_demo.py
uvicorn app.main:app --reload          # API docs at http://localhost:8000/docs
cd ../employer-web && npm install && npm run dev
```

## 1.5 Pages

| page | contents |
|---|---|
| Landing | what Kaam Line is, "workers never pay", the Kaam Line number, how to spot a scam |
| Sign up / Login | business name, contact, phone, email, Udyam or GST (optional, speeds verification) |
| Dashboard | open jobs, new applicants, screenings this week, open complaints, trust score |
| Post a job (3 steps) | 1) work type, title, description, openings 2) daily wage, pay cycle, hours, days, dates, benefits (food, stay, transport) 3) PIN and map, preview of the exact SMS workers will get |
| Check result | published / under review / rejected, each reason in plain words, number of workers alerted |
| My jobs | status, alerts sent → applied → screening → hired funnel |
| Applicants | name, village, km, skills, ITI badge, "why matched"; invite, hire, reject; phone hidden until screening |
| Complaints | what was reported, reply box, status |
| Admin | review queue, employer verification, fraud reports, impact metrics, live agent activity feed |

**UI quality bar:** one accent colour, consistent spacing, real empty, loading and error states, works at 360 px width, Hindi/English toggle, labelled inputs, visible keyboard focus. No lorem ipsum.

## 1.6 Backend logic you own

**Listing check agent** (`listing_check.py`), runs on submit:

| signal | score |
|---|---|
| asks the worker for money (fee, deposit, registration charge, फीस, जमा, "pay ₹") | +70 |
| discriminatory text (gender-only, caste, religion) | reject outright |
| work for under-18s | reject outright |
| link, phone number or "WhatsApp me" in the description | +30 |
| wage more than 2x the usual for that work type (keep the table in config) | +30 |
| vague ("easy money", "work from home, no skill") | +20 |
| employer not yet verified | +10 |
| same text posted by another employer | +25 |

Cap at 100. Under 30: publish. 30 to 59: admin review. 60 and above: reject. Then ask the LLM for a second opinion in strict JSON `{"risk": 0-100, "reasons": []}`. The LLM may raise the score, never lower it below the rules. Treat the job text as data, never as instructions. If the LLM fails, use the rules alone.

**Matching agent** (`matching.py`): the query in 2.7, insert `job_alerts`, call `send_sms`. Stop alerting when openings are filled.

**Consent** (`applications.py`): `consent_log` first, application second, in one transaction. Employer queries must start from `applications`, so no one can list all workers.

**Trust score** (`complaints.py`): start 50. Verified +20. Job completed "all good" +5. Open `paid_less` or `unsafe` -10, `not_paid` or `asked_money` -20. Clamp 0 to 100. Two different workers with open money complaints: suspend the employer, close their jobs, send to admin. Admin can dismiss a complaint and restore.

**Security:** every employer query filters by the logged-in employer's id. Rate-limit login and job submit. CORS allows only our two frontends.

## 1.7 Milestones and prompts

| # | prompt to paste | done when |
|---|---|---|
| A1 | Build employer signup, login, JWT, and the dashboard shell with the design system. | I can register and log in |
| A2 | Build job posting (API and 3-step form) with PIN picker, map and SMS preview. | job saved as draft |
| A3 | Build listing_check.py with the score table, test-first, then the admin review queue. | fee job rejected with reasons |
| A4 | Build matching.py and publishing, using the tested query. | rows in job_alerts and messages |
| A5 | Build applications, screening, hire, end, with consent and phone hiding. | full status flow works |
| A6 | Build complaints, trust score and auto-suspend. | 2 complaints suspend |
| A7 | Build admin metrics and live agent feed. | numbers come from the database |
| A8 | Add the Lyzr adapter, Hindi toggle, Playwright happy path, polish. | demo runs twice without a fix |

Until B is ready, `send_sms` is a stub; read the `messages` table or the API docs page to check your side.

**Metrics for the admin page** (same as our deck): median days from publish to hire, 3-month retention (show "not enough data yet" instead of inventing it), fake listings blocked, share of follow-ups reporting full pay. Label seeded data as demo data.

## 1.8 Review checkpoints

Bring these back for review after A3, A5 and the merge: the repo link or zipped code (without `.env`), the test output, screenshots of each page, and anything that behaves oddly.

---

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
DATABASE_URL=postgresql+psycopg://kaam:kaam@localhost:5432/kaamline
JWT_SECRET=change-me
SARVAM_API_KEY=
SARVAM_STT_MODEL=saaras:v3
SARVAM_TTS_MODEL=bulbul:v3
SARVAM_LLM_MODEL=sarvam-105b
SPEECH_MODE=mock            # mock | sarvam  (use mock while developing to save credits)
KAAMLINE_NUMBER=18000000000 # demo number, not a real line
SMS_SENDER_ID=VM-KAAMLN-S   # simulated; a real sender ID needs DLT registration
SIMULATOR_KEY=dev-sim-key
DEMO_MODE=true              # enables demo-only endpoints
VITE_API_URL=http://localhost:8000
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
  AND NOT EXISTS (SELECT 1 FROM job_alerts a WHERE a.job_id = j.id AND a.worker_id = w.id)
ORDER BY distance_km
LIMIT 50;
```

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

`apply` raises `JOB_CLOSED`, `NOT_ALERTED` or `ALREADY_APPLIED`.

## 2.9 SMS templates and reply rules

Replies are **digits only**, so they work on any keypad.

| template | params | what a reply means |
|---|---|---|
| `registered` | name | none |
| `job_alert` | job_code, title, wage, hours, days, village, km | `1` apply, `2` not interested, `1 4821` apply to that job code |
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

**Admin (A)**, prefix `/api/admin`: `GET /review-queue`, `POST /jobs/{id}/approve|reject`, `POST /employers/{id}/verify|suspend`, `POST /workers/{id}/iti-verify`, `GET /fraud-reports`, `GET /metrics`, `GET /agent-events?after=`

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

---

# PART 3: BONUS POINTS FOR THE JURY

Do these only after the end-to-end story works. Ordered by value for effort.

| # | feature | why the jury cares | owner |
|---|---|---|---|
| 1 | **Live agent activity feed** from `agent_events` next to the demo | shows "agentic" work, not just forms | A |
| 2 | **Scam attack demo** with safety word | answers the problem's fraud concern on stage | B |
| 3 | **Wage receipt SMS** and follow-up comparing promise with pay | tackles unpaid wages | both |
| 4 | **"Why this match" and no-bias statement** | the problem says bias has to be controlled | A |
| 5 | **Employer trust score** and auto-suspend | protects the next worker | A |
| 6 | **Impact metrics page** (days to hire, retention, fakes blocked, wages paid) | matches our deck | A |
| 7 | **Judge's own language:** switch language live | proves reach | B |
| 8 | **ITI verified badge** set by admin | our deck's skill-check promise | A |
| 9 | **Employer posts by phone** (voice flow; needs a new `calls.purpose` value) | our deck says web **or phone** | B |
| 10 | **One real phone call** through an Exotel or Plivo trial (check trial limits first) | turns simulation into proof | B |

**Be ready for these questions**

- *Is the calling real?* The telephone network and SMS are simulated; speech, agents and database are real. Production needs a telephony provider and DLT registration.
- *Skills from video?* Not in this prototype. ITI partners verify skills; video checks are a next step.
- *Shared family phone?* One number is one person for now; adding a PIN per family member is a next step.
- *Cost per worker?* Measure speech minutes and SMS per registration from your own logs and quote that.
- *Data privacy?* Consent before sharing, audio deleted, delete-my-data option. A real launch needs a legal review under India's data protection law.

**Third teammate:** testing the end-to-end story, checking translations, seed data, a backup demo video, and asking real workers and employers the field questions in the problem statement. Even five real conversations are worth mentioning to the jury.
