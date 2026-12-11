-- Job Hunt Monitor: Step 1 schema.
-- Run with: docker exec -i jobhunt-postgres psql -U postgres -d jobhunt < schema.sql

CREATE TABLE IF NOT EXISTS jobs (
    id           SERIAL PRIMARY KEY,
    source       TEXT NOT NULL,          -- e.g. 'hackernews'
    external_id  TEXT NOT NULL,          -- the source's own id for this post
    title        TEXT NOT NULL,
    url          TEXT,
    posted_at    TIMESTAMPTZ,            -- when the source says it was posted
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),  -- when WE first saw it
    last_seen_at  TIMESTAMPTZ NOT NULL DEFAULT now(),  -- when WE last saw it still listed
    UNIQUE (source, external_id)
);

CREATE INDEX IF NOT EXISTS idx_jobs_first_seen_at ON jobs (first_seen_at DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_posted_at ON jobs (posted_at DESC);
