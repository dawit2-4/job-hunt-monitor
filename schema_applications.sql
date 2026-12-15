-- Job Hunt Monitor: applications + deadlines schema (Step 4 DDL only).
-- Run AFTER schema_step2.sql:
--   Get-Content schema_applications.sql | docker exec -i jobhunt-postgres psql -U postgres -d jobhunt
--
-- This file is only the table definitions, extracted from the old
-- schema_step4.sql so docker-compose can create the tables without
-- loading anyone's personal seed data. Seed rows live separately:
-- seed_example.sql (fake rows, committed) and seed_private.sql
-- (the author's real applications, git-ignored, never committed).
--
-- `jobs.deadline` is for roles you have NOT applied to yet (a closing
-- date you want to be warned about). `applications.deadline` is the
-- same idea for roles already in your pipeline.
--
-- Statuses: todo (not submitted yet / undecided), applied, waiting
-- (applied, no reply yet), rejected, interview, offer, withdrawn.
-- `applied_on` is NULL where the date is not known — never invented.

ALTER TABLE jobs ADD COLUMN IF NOT EXISTS deadline DATE;

CREATE TABLE IF NOT EXISTS applications (
    id           SERIAL PRIMARY KEY,
    job_id       INTEGER REFERENCES jobs (id) ON DELETE SET NULL,
    company      TEXT NOT NULL,
    role         TEXT NOT NULL,
    url          TEXT,
    status       TEXT NOT NULL DEFAULT 'todo'
                 CHECK (status IN ('todo', 'applied', 'waiting',
                                   'rejected', 'interview', 'offer',
                                   'withdrawn')),
    applied_on   DATE,              -- NULL when the date is not known
    deadline     DATE,              -- NULL when there is no known deadline
    last_reply_on DATE,             -- NULL when no reply has arrived
    notes        TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (company, role)   -- one row per company+role, so re-running a seed cannot duplicate rows
);

CREATE INDEX IF NOT EXISTS idx_applications_status ON applications (status);
CREATE INDEX IF NOT EXISTS idx_applications_deadline ON applications (deadline);
