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
