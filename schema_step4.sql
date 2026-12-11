-- Job Hunt Monitor: Step 4 schema — applications + deadlines.
-- Run AFTER schema_step2.sql:
--   Get-Content schema_step4.sql | docker exec -i jobhunt-postgres psql -U postgres -d jobhunt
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
    UNIQUE (company, role)   -- one row per company+role, so re-running this file cannot duplicate the seed
);

CREATE INDEX IF NOT EXISTS idx_applications_status ON applications (status);
CREATE INDEX IF NOT EXISTS idx_applications_deadline ON applications (deadline);

-- ==========================================================================
-- Seed: Dawit's REAL applications, as known on 2026-12-10.
-- Only the two dates below are known (2026-12-08). Every other
-- applied_on is deliberately NULL — do not fill these in from memory.
-- Re-running this file is safe: ON CONFLICT does nothing.
-- ==========================================================================

INSERT INTO applications (company, role, status, applied_on, notes) VALUES
  ('adjoe', 'Junior Go Backend Developer', 'waiting', '2026-12-08',
   'Applied by Dawit. Confirmation email arrived 2026-12-08 11:21 EAT. Salary expectation given: EUR 55,000-60,000.'),
  ('Stripe', 'Software Engineer, New Grad EU', 'waiting', '2026-12-08',
   'Applied by Dawit. Replies go to birhanud316@gmail.com, NOT the connected Gmail — check that inbox.'),
  ('Crossjoin Solutions', 'Software Engineer', 'rejected', NULL,
   'Rejected 2026-12-03: no current project matched the profile.'),
  ('Plata', 'System Analyst Junior+', 'rejected', NULL,
   'Rejected 2026-12-02.'),
  ('Cmic Api', 'Junior Software Engineer', 'waiting', NULL,
   'Application complete 2026-11-30 via ZipRecruiter. No response found.'),
  ('StartupHeroes', 'Software Engineer (Remote)', 'waiting', NULL,
   'Applied 2026-11-30 via Jobgether. Explicitly remote. No response found.'),
  ('Junior ACE', 'Software Engineer', 'waiting', NULL,
   'Submitted 2026-12-01 via Workable. Company shown only as "Company". No response found.'),
  ('Oscar Health', 'Software Engineering Intern', 'waiting', NULL,
   'Confirmation 2026-12-02. No decision found.'),
  ('Odoo', 'Software Developer, Belgium (hybrid)', 'todo', NULL,
   'NOT submitted yet — needs passport number and passport scan.'),
  ('MixRank', 'Junior Software Engineer, remote global', 'todo', NULL,
   'NOT submitted yet. Message to Kiran drafted, waiting for Dawit to approve the exact text.'),
  ('Softwire', 'Graduate Consultant Software Engineer 2027', 'todo', NULL,
   'Undecided whether to apply. GBP 45,000 + profit share, visa sponsorship stated, start Sep/Nov 2027.')
ON CONFLICT DO NOTHING;

-- Deadlines for programmes Dawit is tracking (not applied to yet).
-- Revolut: the posting only says recruitment closes Dec 2026 — no exact
-- day was stated, so 2026-12-31 is used as the end of the month and the
-- note says so. Do not treat it as an exact deadline.
INSERT INTO applications (company, role, status, deadline, notes) VALUES
  ('Barclays', 'Technology Developer Graduate Programme 2027, Prague', 'todo', '2027-01-15',
   'Deadline 15 January 2027, from the programme listing.'),
  ('Optiver', 'Career Kickstarter: Tech 2027, Amsterdam', 'todo', '2027-02-07',
   'Applications close 7 Feb 2027 17:00 CET. All-expenses-paid event 10-14 May 2027.'),
  ('Revolut', 'Graduate Programme 2027: Applied AI Engineer', 'todo', '2026-12-31',
   'Recruitment closes Dec 2026 — exact day NOT stated in the posting, so 2026-12-31 is the end-of-month placeholder.')
ON CONFLICT DO NOTHING;
