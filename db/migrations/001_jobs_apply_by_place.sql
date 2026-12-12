-- 2026-12-12. Adds the last day to apply and the picked locality to jobs. Safe to run more than once.
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS apply_by DATE;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS place TEXT;
