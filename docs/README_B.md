# Kaam Line: README B (Phone simulator, voice agent, SMS, Sarvam, scam shield)

**Owner:** Teammate (called **B** below). Sanjay, on the employer website, is **A**.
**Team:** eldenlords, problem 8.2, Agentic AI.

# PART 1: YOUR WORK

## 1.1 How to use this file with Claude Code

1. Wait for A to push Phase 0 (section 2.12), then clone the repo. Do not create your own database design.
2. Save this file as `docs/README_B.md`.
3. Build one milestone at a time. Paste the prompt, review, run, commit.
4. Start each session with: *"Read CLAUDE.md, docs/CONTRACT.md and docs/README_B.md. I am B. Only edit B-owned files."*

## 1.2 What you are building

A web app that looks and behaves like a phone, to prove Kaam Line works on **any** handset. It has two apps only: **Phone** and **Messages**. It simulates the telephone network; the voice agent and database behind it are real. Say this openly to the jury.

## 1.3 Your tech stack

| layer | choice |
|---|---|
| App | A website: React + Vite + TypeScript. No app store, no install needed |
| UI | Tailwind CSS plus hand-written CSS for the 3D keys, Framer Motion for transitions |
| State | Zustand (shared by both phone modes) |
| Audio | Web Audio API (key tones, ring, beep), MediaRecorder (microphone) |
| Backend | the shared FastAPI app: `routers/phone`, `services/ivr, sms, templates, sarvam, followup, shield` |
| Speech | Sarvam speech-to-text, text-to-speech, translation |
| Tests | pytest for the call state machine |

The microphone works only on `localhost` or HTTPS.

**Optional, after B8:** make it installable as a PWA (`vite-plugin-pwa`) so it opens full screen from an Android home screen. On a real phone's small screen, show only the simulated screen and keys, and move the mode buttons and demo panel into a slide-out menu. This needs HTTPS hosting and a reachable backend.

## 1.4 Run it

```bash
git clone <repo> && cd kaam-line && cp .env.example .env
docker compose up -d
cd backend && python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt && python seed_demo.py
uvicorn app.main:app --reload
cd ../phone-sim && npm install && npm run dev -- --port 5174
```

## 1.5 Screen layout

The phone is centred. On its **right**, two mode buttons: **Keypad phone** (default) and **Smartphone**. Under them a small demo panel: SIM number picker (several test workers), "Send scam SMS", "Scam call", "Run follow-ups", and a live transcript with the current call step so the jury can see the AI working.

Switching mode keeps the same number, messages and call.

### Keypad mode

Dark navy candy-bar handset, top to bottom: earpiece slot, small colour screen (about 4:5), brand text **KaamPhone** (our own name, no real company's logo), left and right soft keys, green call and red end keys, round centre button with up/down navigation, then a 3x4 pad: `1`, `2 abc`, `3 def`, `4 ghi`, `5 jkl`, `6 mno`, `7 pqrs`, `8 tuv`, `9 wxyz`, `*`, `0`, `#`, with small Hindi letters as on Indian handsets.

- **3D keys:** gradient face, bottom edge shadow, move down 2 px and lose the shadow on press, click sound and DTMF tone.
- **Screens:** home (clock, date, unread icon), menu (Phone, Messages), dialer, calling, incoming, in call, inbox, message, reply.
- The screen is not touchable. Everything is done with keys: soft keys do what the screen labels say, nav moves, green calls or answers, red ends or goes home.
- The computer keyboard also works (digits, Enter, Esc, arrows).

### Smartphone mode

Modern frame, status bar, home screen with just the two app icons, on-screen dialer with large round keys, full-screen incoming and in-call views with a Keypad button, chat-style message thread with a text box.

**Both modes** use the same hooks (`useCall`, `useMessages`). Only the presentation differs, so features cannot drift apart. Text must render in all 11 scripts (use Noto Sans fonts).

## 1.6 Sarvam AI: is it OK and is it free?

**Yes, it fits. It is not free forever.** Checked on 8 December 2026 on [Sarvam's pricing page](https://docs.sarvam.ai/api/getting-started/pricing):

- ₹100 of free credits once per verified signup; they do not expire.
- Speech-to-text ₹0.49 per minute (about 200 minutes if spent only on this).
- Text-to-speech with `bulbul:v3` ₹3 per 1,000 characters (about 33,000 characters if spent only on this).
- Translation ₹2 per 1,000 characters. All share the same ₹100, prices exclude GST.
- Speech-to-text covers 22 Indian languages plus English; the short-audio API takes up to 30 seconds per request and accepts WebM.
- Text-to-speech `bulbul:v3` covers **11** languages (10 Indian plus English), so our menu offers exactly those.

**Make the credits last**

1. Develop with `SPEECH_MODE=mock` (typed answers, browser voice).
2. **Cache every generated audio file** by hash of (text, language, voice, model). Fixed prompts are paid for once.
3. Translate fixed prompts and SMS templates once, store them in `templates.py` or JSON, and have a speaker of each language you demo read them.
4. Cap recordings at 10 seconds.
5. Check the balance before the demo.

Before writing `sarvam.py`, tell Claude Code: *"Read the current Sarvam API docs at docs.sarvam.ai for speech-to-text, text-to-speech and translate, and use their exact parameter names."* The pricing page lists newer models too; keep model names in `.env`. If Sarvam fails during a call, fall back to keypad input and cached audio, never a dead call.

## 1.7 Call flows (`ivr.py`)

A server-side state machine: `calls.step` plus `calls.context`. Each request returns one **Step**.

**First contact (missed call, free for the worker):** worker dials Kaam Line → rings twice → disconnects → "Kaam Line is calling you back" → incoming call → worker answers.

**Registration**

| step | agent says (in chosen language) | input |
|---|---|---|
| language | "हिंदी के लिए 1 दबाएँ, For English press 2 ..." (`*` for more) | digit |
| consent | "Kaam Line is free and never asks for money. To register for jobs press 1." | digit |
| age | "If you are 18 or older press 1." Otherwise end politely. | digit |
| name | "After the beep, say your name." → "You said ___. 1 correct, 2 say again" | speech |
| address | "After the beep, say your village and district." → confirm | speech |
| pincode | "Enter your 6-digit PIN code." | digits |
| work | "1 farm, 2 construction, 3 factory, 4 shop, 5 delivery or driving, 6 electrical or plumbing, 7 tailoring, 8 home work. Press # when done." | digits |
| distance | "How far can you travel? 1: 5 km, 2: 10 km, 3: 25 km, 4: 50 km" | digit |
| wage | "Enter the lowest daily wage you will accept, then #." | digits |
| safety word | "Choose a secret word. Every time we call, we will say it first. Say it after the beep." → confirm | speech |
| done | save as `active`, send `registered` SMS, call `matching.alert_worker` | |

- The beep plays, then recording starts. Silence or unclear: repeat twice, then offer keypad or end and resume later from the same step.
- PIN not in `pincodes`: ask again.
- Code 5 maps to `delivery` and `driving`; 6 to `electrical` and `plumbing`.
- One number is one person (`workers.phone` is unique). A known number never re-registers; it gets the menu.
- Delete the audio after transcription.

**Returning caller menu:** safety word first only on calls **we** place. Then `1` jobs near me (press 1 to apply), `2` my applications, `3` check a job code is real, `4` tell us about your work or wages, `5` report a scam (enter the number), `6` change my details, `9` delete my data (confirm twice; blank personal fields, set `deleted`).

**Follow-up call:** safety word → "Did you get ₹___ per day as promised? 1 yes, 2 less, 3 nothing, 4 unsafe or other problem" → `complaints.record_outcome`. For 2 or 3, read the free help options: file on the Labour Ministry's SAMADHAN portal (samadhan.labour.gov.in), or ask the e-Shram helpdesk 14434 for guidance. Keep these in config and confirm them with a local labour office.

## 1.8 SMS (`sms.py`, `templates.py`)

Follow table 2.9 exactly. Store both directions in `messages`. Send in `workers.language`. Reply parser: trim, accept local-script digits, unknown text gets a short help SMS.

## 1.9 Scam shield (`shield.py`): stopping people who impersonate us

No system can stop a stranger from calling a phone. The aim is that a worker can **tell** it is fake and can **check** it.

1. **One golden rule, repeated everywhere:** Kaam Line never asks for money, OTP, UPI PIN, bank or Aadhaar details. Anyone who does is a fraud.
2. **Secret safety word:** every call we place starts with the worker's word. A scammer does not know it. Never send it by SMS or show it to employers or on the transcript panel.
3. **Hang up and call back:** "In doubt, cut the call and give a missed call to our number yourself."
4. **Job code check:** every alert has a 4-digit code. Menu `3` says whether that job is real, open, and was sent to this number.
5. **One identity:** one number and one sender ID. Real launch needs DLT-registered headers; in India the `-S` suffix marks service messages.
6. **Report:** menu `5` or SMS `0`. Two different workers reporting one number sends `fraud_warning` to everyone alerted in the last 30 days (only the last 4 digits shown) and flags it for admin.
7. **Where to report outside Kaam Line:** Chakshu on sancharsaathi.gov.in for suspicious calls or SMS; **1930** or cybercrime.gov.in if money was lost.
8. **Privacy:** employers see a number only from screening onwards.

**Demo:** "Scam SMS" arrives from an ordinary `+91` number: "Pay ₹500 to confirm your job". "Scam call" has no safety word and asks for money. The simulator may label them for the jury **after** the worker acts. A real keypad phone cannot warn by itself, which is why the protection rests on habits and checks.

## 1.10 Milestones and prompts

| # | prompt to paste | done when |
|---|---|---|
| B1 | Build the two phone shells, mode switch, 3D keypad and on-screen dialer with sounds. | numbers can be typed in both |
| B2 | Build sms.py, templates, phone message endpoints, inbox and reply UI. | stored SMS show in both modes |
| B3 | Build ivr.py registration with SPEECH_MODE=mock, test-first, plus call screens and missed-call callback. | a new worker reaches `active` |
| B4 | Add sarvam.py with audio caching and microphone recording. | registration works by voice in Hindi |
| B5 | Add reply handling, menu, apply by call. | applicant appears in the database |
| B6 | Add follow-up SMS and call. | complaint row created |
| B7 | Add shield.py and the scam demo. | report and warning work |
| B8 | Add languages, transcript panel, polish, offline fallback. | demo runs twice without a fix |

Until A is ready, insert test jobs and SMS with `seed_demo.py`; `apply` is a stub.

## 1.11 Review checkpoints

Bring these back for review after B3, B5 and the merge: the repo link or zipped code (without `.env`), test output, a screen recording of both modes, and anything that behaves oddly.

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
