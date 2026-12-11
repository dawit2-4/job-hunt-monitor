-- Job Hunt Monitor: Step 2 schema changes.
-- Run AFTER schema.sql (Step 1), BEFORE running the updated crawler:
--   Get-Content schema_step2.sql | docker exec -i jobhunt-postgres psql -U postgres -d jobhunt
--
-- Why: Step 2 stores the filter decision on each job (so the "matches"
-- query is a simple WHERE), plus the company/location that the HTML
-- crawler (Step 3) can extract. Existing Step 1 rows get NULLs here
-- and are backfilled the next time crawler.py sees them again.

ALTER TABLE jobs ADD COLUMN IF NOT EXISTS company   TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS location  TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS is_match  BOOLEAN;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS match_reason TEXT;

CREATE INDEX IF NOT EXISTS idx_jobs_is_match ON jobs (is_match, first_seen_at DESC);
