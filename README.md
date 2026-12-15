Job Hunt Monitor
A small Python project that crawls public job boards, stores the
listings in PostgreSQL, and shows only what's actually new — so
you stop re-reading the same listings every morning and stop
missing deadlines.
It started as a learning project built around a real daily
problem: checking lots of job boards by hand for junior software
roles open to EMEA, remote or with visa sponsorship stated, and
keeping track of applications and replies across different
inboxes.
What it does
Crawls public sources — Hacker News job stories (JSON API)
and Y Combinator's job board (HTML). One page per run, with an
identifying User-Agent and a 2-second delay.
Stores jobs in PostgreSQL — title, company, location, URL,
when the source posted it, and when we first/last saw it.
Re-running a crawler only inserts jobs it hasn't seen before.
Filters for junior / EMEA roles — keyword rules (see
"How the filter works" below). A job is a match only if it
looks junior AND (remote/EMEA OR sponsorship stated) AND not
senior.
Shows what's new — new_today.py lists jobs first seen in
the last 24 hours; matches_today.py lists only the matching
ones.
Tracks applications and deadlines — an applications
table with status, applied date, deadline and last reply, plus
deadlines.py (what closes soon) and waiting.py (who has
been silent longest).
Honest limits
The filter is keyword-based and approximate. It only sees
the job title (plus, for the YC board, the card text) — not
the full description. A title with no level signal at all
("Software Engineer") is not a match; we would rather miss a
maybe-junior role than flood the list with senior ones.
Matches may be empty on some days. On 2026-12-10, the
Hacker News + YC pages together held 67 listings and 0
matched the filter — every one was senior or had no junior
signal. That is the filter working as designed, not a bug:
an empty matches list is a real answer.
Only the two public sources above are crawled. No logins, no
JavaScript-rendered pages, no private data.
Requirements
Python 3.12+
Docker with a PostgreSQL container (see Setup), or any
PostgreSQL you can reach via DATABASE_URL
No paid services. The crawlers need no API keys; the optional
API service below uses one key of your own (see "API").
Setup

1. Start PostgreSQL in Docker
   docker run --name jobhunt-postgres `  -e POSTGRES_PASSWORD=<your-password>`
   -e POSTGRES_DB=jobhunt `  -p 5436:5432`
   -d postgres:16
   Use your own password — never put a real password in this repo.
   Port 5436 is used on the host so it doesn't clash with another
   Postgres on 5432; the container still listens on 5432 inside.
   Check it is up:
   docker ps
   docker exec -it jobhunt-postgres psql -U postgres -d jobhunt
   Type \q at the jobhunt=# prompt to quit.
2. Create a virtual environment and install dependencies
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   requirements.txt is requests, psycopg[binary],
   beautifulsoup4 and pytest.
3. Set DATABASE_URL (required, every new shell)
   There is no default password in this repo. Every script
   reads the connection from the DATABASE_URL environment
   variable and fails with a clear message if it is not set:
   $env:DATABASE_URL = "postgresql://postgres:<your-password>@localhost:5436/jobhunt"
Replace <your-password> with the password from step 1.
To make it permanent for your user (so you don't have to set
it in every new PowerShell window):
[Environment]::SetEnvironmentVariable("DATABASE_URL", "postgresql://postgres:<your-password>@localhost:5436/jobhunt", "User")
Then open a new PowerShell window for it to take effect.
Running it
All commands run from this folder, with the virtual
environment activated. PowerShell does not support the
< redirect, so schema files are piped in with
Get-Content ... | instead.
Step 1 — Hacker News jobs, end to end
Get-Content schema.sql | docker exec -i jobhunt-postgres psql -U postgres -d jobhunt
python crawler.py
python new_today.py
crawler.py fetches the latest Hacker News job stories and
stores them. Run it again any time — it only inserts jobs it
hasn't seen before.
Step 2 — Junior / EMEA filtering
python -m pytest test_filter.py -v
Get-Content schema_step2.sql | docker exec -i jobhunt-postgres psql -U postgres -d jobhunt
python crawler.py
python matches_today.py            # matches from the last 24 hours
python matches_today.py --days 7   # matches from the last 7 days
filter.py judges each job with plain keyword rules: junior
signals (junior, entry-level, new grad, graduate, early career,
intern, 0–2 / 0–3 years), senior exclusions (senior, staff,
principal, lead, manager, head of, director, VP, chief, 5+ /
7+ / 10+ years), remote/EMEA signals (remote, EMEA, Europe,
worldwide, global, distributed, anywhere) and sponsorship
signals (visa sponsorship, sponsorship, relocation, visa).
test_filter.py checks those rules with 19 cases and needs
no database.
Step 3 — A real HTML job board (Y Combinator jobs)
python crawler_html.py
python matches_today.py --days 7
crawler_html.py fetches one page —
https://www.ycombinator.com/jobs/role/software-engineer —
and parses the listings with BeautifulSoup. The page is public,
needs no login and no JavaScript, and its robots.txt allows
/ for all crawlers (it only disallows /verify/*,
/library?* and /companies?* query pages; the pages we
fetch are not disallowed). Other boards tested the same day
and rejected: RemoteOK (jobs load by JavaScript — only
placeholders in the HTML), Jobgether (403), WorkAtAStartup
(406), Odoo careers (timed out), Canonical careers (no job
links in the HTML).
If pip install beautifulsoup4 fails on your machine (PyPI
unreachable — seen on Windows 2026-12-10), use the
standard-library version instead. It parses the same page
with html.parser and needs no extra install:
python crawler_html_stdlib.py
Step 4 — Applications and deadlines
Get-Content schema_applications.sql | docker exec -i jobhunt-postgres psql -U postgres -d jobhunt
Get-Content seed_example.sql | docker exec -i jobhunt-postgres psql -U postgres -d jobhunt
python deadlines.py            # closing in the next 14 days
python deadlines.py --days 30  # closing in the next 30 days
python waiting.py              # applications waiting longest, no reply
schema_applications.sql adds the applications table (and a
deadline column on jobs). Seed rows are separate:
seed_example.sql holds fake example rows, while the author's
own applications live in seed_private.sql, which is
git-ignored and never committed — personal project data, not
sample data. Where a date is not known it is NULL, never
invented. Re-running a seed file is safe (one row per
company+role).
Project structure
File
What it is
schema.sql
Step 1: the jobs table
schema_step2.sql
Step 2: is_match, match_reason, company, location
schema_applications.sql
Step 4: applications table + jobs.deadline (DDL only)
seed_example.sql
Fake example application rows
seed_private.sql
The author's real applications (git-ignored, not in the repo)
crawler.py
Steps 1–2: Hacker News job stories, with filtering
crawler_html.py
Step 3: Y Combinator jobs (HTML + BeautifulSoup)
crawler_html_stdlib.py
Step 3, stdlib-only version (no BeautifulSoup needed)
filter.py
Step 2: the junior/EMEA keyword rules
test_filter.py
Step 2: tests for the filter (no DB needed)
new_today.py
Step 1: jobs first seen in the last 24 hours
matches_today.py
Step 2: only matching jobs, --days N
deadlines.py
Step 4: deadlines closing soon
waiting.py
Step 4: applications waiting longest
db.py
One shared database connection, from DATABASE_URL only
daily_run.ps1
Daily run: both crawlers + matches, deadlines, waiting → daily_summary.txt
setup_daily_run.ps1
One-time setup: registers the 07:00 daily Task Scheduler task
requirements.txt
requests, psycopg[binary], beautifulsoup4, pytest
api/
Read-only FastAPI service over the same database (see "API")
tests/test_api.py
API tests against an in-memory fake repository (no DB needed)
requirements-api.txt
fastapi, uvicorn, pydantic, psycopg[binary,pool], httpx (tests)
Dockerfile / docker-compose.yml
API image, and Postgres + API stack for local use
Daily automatic run
daily_run.ps1 runs both crawlers and writes the morning
summary to daily_summary.txt in this folder (overwritten
each run; daily_run.log keeps a history). It starts the
Postgres container if it is stopped, and uses the stdlib YC
crawler, so it needs no BeautifulSoup install.
One-time setup — first make DATABASE_URL permanent
for your user (Task Scheduler runs non-interactively, so a
$env:DATABASE_URL set in one PowerShell window will not
   be visible to it):
   [Environment]::SetEnvironmentVariable("DATABASE_URL", "postgresql://postgres:<your-password>@localhost:5436/jobhunt", "User")
   Close and reopen PowerShell, then, from this folder:
   .\setup_daily_run.ps1
   That registers a Task Scheduler task, "Job Hunt Monitor",
   running daily at 07:00. Test it immediately with:
   powershell -ExecutionPolicy Bypass -File ".\daily_run.ps1"
   Then open daily_summary.txt — it should list the HN and
   YC crawl results, matching jobs from the last 24 hours,
   deadlines in the next 30 days, and applications waiting
   for a reply. To run it manually any morning: .\daily_run.ps1.
   Notes: Docker Desktop must be running for the 07:00 run to
   reach Postgres (the script starts the container, but it
   cannot start Docker Desktop itself). If your laptop is off
   or asleep at 07:00, the task is set to start as soon as
   possible afterwards. daily_summary.txt is git-ignored —
   it holds your own applications, so it never goes to GitHub.
API
A small read-only FastAPI service (api/) over the same
database. It only reads what the crawlers stored — crawler
and filter behaviour are unchanged. Every route except
/health requires an X-API-Key header matching the API_KEY
environment variable.
Run it locally (Postgres from the Setup steps, schema loaded):
   pip install -r requirements-api.txt
   $env:DATABASE_URL = "postgresql://postgres:<your-password>@localhost:5436/jobhunt"
   $env:API_KEY = "<a long random value>"
   uvicorn api.main:app --reload
Then open http://127.0.0.1:8000/docs for interactive docs.
Or run the whole stack (Postgres + API) with Docker Compose.
On first start Postgres loads schema.sql, schema_step2.sql
and schema_applications.sql in that order; no seed rows are
loaded. API_KEY is required:
   $env:API_KEY = "<a long random value>"
   docker compose up --build
Endpoints (all GET, all read-only):
   /health                 no auth; {"status": "ok"}
   /jobs                   filters: source, is_match, q
                           (title/company, case-insensitive),
                           days (first seen within N days)
   /jobs/{id}              one job, 404 if missing
   /jobs/new?hours=24      new_today.py logic
   /jobs/matches?days=7    matches_today.py logic
   /deadlines?days=14      deadlines.py logic (applications
                           and jobs, soonest first)
   /applications?status=   waiting.py logic; without status
                           it is exactly waiting.py
                           (status=waiting, longest first)
   /stats?days=7           totals, new in period, per source
List endpoints return {total, limit, offset, items} and take
limit (1..100, default 50) and offset (>= 0); out-of-range
values return 422.
Examples (PowerShell: curl.exe, not the curl alias):
   curl.exe http://127.0.0.1:8000/health
   curl.exe -H "X-API-Key: <your key>" "http://127.0.0.1:8000/jobs?is_match=true&days=7"
   curl.exe -H "X-API-Key: <your key>" "http://127.0.0.1:8000/jobs?q=junior&limit=10"
   curl.exe -H "X-API-Key: <your key>" "http://127.0.0.1:8000/deadlines?days=14"
   curl.exe -H "X-API-Key: <your key>" "http://127.0.0.1:8000/applications"
   curl.exe -H "X-API-Key: <your key>" "http://127.0.0.1:8000/stats?days=7"
Design decisions:
   Repository pattern — routes depend on a Repository
   Protocol injected with Depends(); the Postgres
   implementation holds all SQL, and tests inject an
   in-memory fake, so API tests need no database:
      python -m pytest -m "not integration"
   Async pool — psycopg 3 AsyncConnectionPool, created in
   the app lifespan from the same DATABASE_URL everything
   else uses, closed on shutdown.
   Auth — X-API-Key compared with secrets.compare_digest.
   If API_KEY is unset the app refuses to start, unless
   ALLOW_NO_AUTH=1 (local development only). /applications
   always requires the key, even then, because it holds
   personal data.
   Pagination limits — limit is capped at 100 so one
   request cannot dump the whole table; total still reports
   the full filtered count.
   One opt-in integration test runs against a real
   DATABASE_URL (schema must already exist, it only reads):
      $env:RUN_INTEGRATION_TESTS = "1"
      python -m pytest tests/test_integration.py -m integration
What's next
Add more sources that actually list junior EMEA roles —
Hacker News and YC alone rarely match.
Filter on the full job description, not just the title.
