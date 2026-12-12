-- 2026-12-13. How long a job lasts, monthly salaries, how the worker is paid. Safe to run more than once.
-- daily_wage stays filled for every job (for a monthly job it is the salary per working day), so matching,
-- the listing check and existing code keep working unchanged.
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS pay_unit TEXT NOT NULL DEFAULT 'day';
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS monthly_salary INT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS job_length TEXT NOT NULL DEFAULT 'short';
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS payment_method TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS training_given BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS pf_esi BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE applications ADD COLUMN IF NOT EXISTS agreed_monthly_salary INT;
DO $$ BEGIN
  ALTER TABLE jobs ADD CONSTRAINT jobs_pay_unit_chk CHECK (pay_unit IN ('day','month'));
EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN
  ALTER TABLE jobs ADD CONSTRAINT jobs_job_length_chk CHECK (job_length IN ('short','seasonal','long_term'));
EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN
  ALTER TABLE jobs ADD CONSTRAINT jobs_payment_method_chk CHECK (payment_method IS NULL OR payment_method IN ('cash','upi','bank'));
EXCEPTION WHEN duplicate_object THEN NULL; END $$;
