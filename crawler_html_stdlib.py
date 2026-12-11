"""Job Hunt Monitor — Step 3 (stdlib version): a real HTML job board.

Same source and behaviour as crawler_html.py, but using ONLY the
Python standard library (html.parser + re) — no BeautifulSoup
needed. Use this version if `pip install beautifulsoup4` fails
on your machine (e.g. PyPI is unreachable), as Dawit hit on
2026-12-10: "Could not find a version that satisfies the
requirement beautifulsoup4 (from versions: none)".

Source: Y Combinator's job board, software-engineer role page
    https://www.ycombinator.com/jobs/role/software-engineer
Public page, no login, no JavaScript needed. robots.txt allows
it (see crawler_html.py header for the full check).

Politeness: one page per run, identifying User-Agent, 2-second
delay before the request. No per-job page fetches.

Usage:
    python crawler_html_stdlib.py
"""

import re
import sys
import time
from html.parser import HTMLParser

import requests

from db import connect
from filter import classify

BASE_URL = "https://www.ycombinator.com"
ROLE_URL = f"{BASE_URL}/jobs/role/software-engineer"
SOURCE = "ycombinator"

HEADERS = {"User-Agent": "JobHuntMonitor/1.0 (learning project; personal job search)"}
TIMEOUT_SECONDS = 25
POLITE_DELAY_SECONDS = 2

JOB_LINK_RE = re.compile(r"^/companies/([^/]+)/jobs/([^/]+)$")
# Strip tags, leaving the text between them.
TAG_RE = re.compile(r"<[^>]+>")


class JobLinkParser(HTMLParser):
    """Collect <a href="/companies/<slug>/jobs/<id>">Title</a> links.

    HTMLParser is in the standard library, so no pip install is
    needed. We record each job link, its text, and the text that
    appeared just before it on the page (used as context for the
    filter — e.g. "Remote" in the card text).
    """

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.listings = []
        self.seen_ids = set()
        self._current = None  # dict for the <a> we are inside, or None
        self._recent_text = ""  # last ~600 chars of page text seen

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        href = dict(attrs).get("href", "")
        match = JOB_LINK_RE.match(href)
        if not match:
            return
        company_slug, job_id = match.groups()
        if job_id in self.seen_ids:
            return
        self.seen_ids.add(job_id)
        self._current = {
            "company_slug": company_slug,
            "job_id": job_id,
            "href": href,
            "title_parts": [],
            "context_before": self._recent_text,
        }

    def handle_data(self, data):
        text = data.strip()
        if not text:
            return
        # Keep a rolling window of recent page text for context.
        self._recent_text = (self._recent_text + " " + text)[-600:]
        if self._current is not None:
            self._current["title_parts"].append(text)

    def handle_endtag(self, tag):
        if tag != "a" or self._current is None:
            return
        cur = self._current
        self._current = None
        title = " ".join(cur["title_parts"]).strip()
        if not title:
            return
        company = cur["company_slug"].replace("-", " ").title()
        context = (cur["context_before"] + " " + title).strip()
        location = "Remote" if re.search(r"\bRemote\b", context, re.IGNORECASE) else None
        self.listings.append({
            "title": title,
            "company": company,
            "location": location,
            "url": BASE_URL + cur["href"],
            "external_id": cur["job_id"],
            "context": context,
        })


def parse_listings(html):
    """Pull (title, company, url, external_id, context) out of the page."""
    parser = JobLinkParser()
    parser.feed(html)
    parser.close()
    return parser.listings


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
