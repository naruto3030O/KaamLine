-- 003: turn on Row-Level Security for every table we own in the public schema (2026-12-16, A).
--
-- Why: Supabase also serves each public table through its REST API (PostgREST) to anyone holding the
-- project URL and the public anon key. With RLS off, that means anyone could read or change workers'
-- phone numbers, jobs and applications. RLS on with no policies closes that API completely.
--
-- Our FastAPI backend is not affected: it connects straight to Postgres as the role that owns these
-- tables, and a table's owner is not subject to its RLS (we do not use FORCE ROW LEVEL SECURITY).
-- Tables owned by other roles (for example PostGIS's spatial_ref_sys on Supabase) are left alone.
-- Safe to run more than once.
DO $$
DECLARE t record;
BEGIN
  FOR t IN
    SELECT c.relname
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public'
      AND c.relkind = 'r'
      AND pg_get_userbyid(c.relowner) = current_user
      AND c.relname <> 'spatial_ref_sys'
  LOOP
    -- quote_ident rather than format(): the migration runner passes this file through psycopg, where the
    -- percent sign is a placeholder, so this file must not contain one
    EXECUTE 'ALTER TABLE public.' || quote_ident(t.relname) || ' ENABLE ROW LEVEL SECURITY';
  END LOOP;
END $$;

-- PostGIS's spatial_ref_sys is owned by Supabase, so its RLS cannot be changed by us. It holds only public
-- map-projection data, but we still take the public API roles off it where we are allowed to.
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon')
     AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated')
     AND to_regclass('public.spatial_ref_sys') IS NOT NULL THEN
    BEGIN
      REVOKE ALL ON public.spatial_ref_sys FROM anon, authenticated;
    EXCEPTION WHEN insufficient_privilege THEN
      NULL;  -- not allowed on this database; nothing to do
    END;
  END IF;
END $$;
