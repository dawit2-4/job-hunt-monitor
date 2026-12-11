"""Job Hunt Monitor — Step 3: a real HTML job board.

Source: Y Combinator's job board, software-engineer role page
    https://www.ycombinator.com/jobs/role/software-engineer

Why this source (tested 2026-12-10 from this VM):
  * Public page, no login, no JavaScript needed — the job listings
    are in the HTML that requests gets back (37 job links found).
  * robots.txt (https://www.ycombinator.com/robots.txt) says,
    for User-Agent: *, "Allow: /" — it only disallows /verify/*,
    /library?* and /companies?* (query-string listing pages).
    The pages we fetch — /jobs/role/software-engineer and
    /companies/<slug>/jobs/<id> — are NOT disallowed.
  * Rejected alternatives, also tested the same day:
      - RemoteOK: page returns 200 but the jobs are loaded by
        JavaScript — the HTML only has placeholder rows, so
        BeautifulSoup finds nothing to parse.
      - Jobgether: 403 Forbidden to plain requests.
      - WorkAtAStartup: 406 Not Acceptable to plain requests.
      - Odoo careers: request timed out.
      - Canonical careers: 200 but no job links in the HTML
        (also JavaScript-rendered).

Politeness: we fetch exactly ONE page per run, with a User-Agent
that identifies the project, and we wait 2 seconds before the
request. No per-job page fetches, no hammering. If YC ever blocks
us, the script prints the HTTP status and stops — it never retries
aggressively.

What we extract per listing: title (the link text), company (from
the URL slug, e.g. "aviator" -> "Aviator"), url, and the listing's
surrounding text as extra context for the Step 2 filter (it often
contains "Remote" / location / salary). A listing missing any of
these is skipped, never crashes the run.

Stored in the same `jobs` table as Step 1, with:
    source = 'ycombinator', external_id = the job id in the URL
    (e.g. "DTTCGHC-software-engineer-forward-deployed").
Re-running only refreshes last_seen_at, same as crawler.py.

Usage:
    python crawler_html.py
"""

import re
import sys
import time

import requests
from bs4 import BeautifulSoup

from db import connect
from filter import classify

BASE_URL = "https://www.ycombinator.com"
ROLE_URL = f"{BASE_URL}/jobs/role/software-engineer"
SOURCE = "ycombinator"

# One polite request per run; identify the project in the User-Agent.
HEADERS = {"User-Agent": "JobHuntMonitor/1.0 (learning project; personal job search)"}
TIMEOUT_SECONDS = 25
POLITE_DELAY_SECONDS = 2

# /companies/<company-slug>/jobs/<job-id> — the per-job links.
JOB_LINK_RE = re.compile(r"^/companies/([^/]+)/jobs/([^/]+)$")


def parse_listings(html):
    """Pull (title, company, url, external_id, context) out of the page.

    Returns a list of dicts. Listings that are missing a title or a
    usable link are skipped quietly — one bad card must never kill
    the whole run.
    """
    soup = BeautifulSoup(html, "html.parser")
    listings = []
    seen_ids = set()

    for link in soup.find_all("a", href=True):
        match = JOB_LINK_RE.match(link["href"])
        if not match:
            continue
        company_slug, job_id = match.groups()
        if job_id in seen_ids:
            continue
        seen_ids.add(job_id)

        title = link.get_text(" ", strip=True)
        if not title:
            continue

        # Company name: the slug is the reliable part ("aviator").
        # Turn it into a readable name ("Aviator"); the full display
        # name is in the card text but is harder to split reliably.
        company = company_slug.replace("-", " ").title()

        # Context: the surrounding card text, e.g.
        # "Aviator (S21) ... Software engineer ... US / Remote (US)".
        # The filter uses it as extra text, so "Remote" in the card
        # counts even when the title does not say it.
        context = ""
        card = link
        for _ in range(4):
            if card.parent is None:
                break
            card = card.parent
        if card is not None:
            context = card.get_text(" ", strip=True)

        location = "Remote" if re.search(r"\bRemote\b", context, re.IGNORECASE) else None

        listings.append({
            "title": title,
            "company": company,
            "location": location,
            "url": BASE_URL + link["href"],
            "external_id": job_id,
            "context": context,
        })

    return listings


def main():
    time.sleep(POLITE_DELAY_SECONDS)  # be polite: one slow request
    try:
        response = requests.get(ROLE_URL, headers=HEADERS, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
    except requests.RequestException as exc:
        print(f"Could not fetch {ROLE_URL}: {exc}", file=sys.stderr)
        print("The site may be down or blocking us — try again later, "
              "do not retry in a loop.", file=sys.stderr)
        return 1

    listings = parse_listings(response.text)
    print(f"Found {len(listings)} listings on the page.")

    new_count = 0
    with connect() as conn:
        with conn.cursor() as cur:
            for job in listings:
                # NOTE: the filter sees the title PLUS the card text.
                # That helps ("Remote" in the card counts), but it can
                # also disqualify a job for a senior word that only
                # appears in the card text (e.g. "reports to the
                # engineering manager"). The result is conservative:
                # we may miss a junior role, but we will not flood
                # the matches list with senior ones.
                decision = classify(job["title"], job["context"])
                cur.execute(
                    """
                    INSERT INTO jobs (source, external_id, title, company,
                                      location, url, is_match, match_reason)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (source, external_id) DO UPDATE
                        SET last_seen_at = now(),
                            title = EXCLUDED.title,
                            company = EXCLUDED.company,
                            location = EXCLUDED.location,
                            is_match = EXCLUDED.is_match,
                            match_reason = EXCLUDED.match_reason
                    RETURNING (xmax = 0) AS inserted
                    """,
                    (SOURCE, job["external_id"], job["title"], job["company"],
                     job["location"], job["url"],
                     decision["is_match"], decision["reason"]),
                )
                if cur.fetchone()[0]:
                    new_count += 1
        conn.commit()

    print(f"Stored {len(listings)} listings, {new_count} new.")
    print("Run `python matches_today.py` to see the junior/remote ones.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
