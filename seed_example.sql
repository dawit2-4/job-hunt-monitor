-- Example seed data — FAKE rows so a fresh checkout can try
-- deadlines.py, waiting.py and the API without anyone's real data.
-- Run AFTER schema_applications.sql:
--   Get-Content seed_example.sql | docker exec -i jobhunt-postgres psql -U postgres -d jobhunt
--
-- Dates are relative to CURRENT_DATE so the examples stay useful
-- whenever you load them. Re-running is safe: ON CONFLICT does nothing.
-- Your own real applications belong in seed_private.sql (git-ignored).

INSERT INTO applications (company, role, status, applied_on, notes) VALUES
  ('Example Corp', 'Junior Software Engineer', 'waiting',
   CURRENT_DATE - INTERVAL '10 days',
   'Fake example row. No reply yet.'),
  ('Sample Labs', 'Graduate Software Engineer', 'waiting', NULL,
   'Fake example row. Applied date unknown, so it sorts last in waiting.py.'),
  ('Demo Systems', 'Software Engineer Intern', 'rejected',
   CURRENT_DATE - INTERVAL '30 days',
   'Fake example row. Rejected.')
ON CONFLICT DO NOTHING;

INSERT INTO applications (company, role, status, deadline, notes) VALUES
  ('Example Corp', 'Technology Graduate Programme', 'todo',
   CURRENT_DATE + INTERVAL '7 days',
   'Fake example row. Deadline in one week.'),
  ('Sample Labs', 'Early Careers Software Engineer', 'todo',
   CURRENT_DATE + INTERVAL '21 days',
   'Fake example row. Deadline in three weeks.')
ON CONFLICT DO NOTHING;
