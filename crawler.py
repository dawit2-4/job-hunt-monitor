"""Job Hunt Monitor — Step 1 crawler.

Fetches the latest job stories from the Hacker News API (a public
JSON API, no login needed) and stores them in PostgreSQL.

Run it again any time: jobs already stored are not duplicated —
their last_seen_at is just refreshed, so new_today.py can tell
what's actually new.

Usage:
    python crawler.py
"""

import sys
from datetime import datetime, timezone

import requests

from db import connect

HN_API = "https://hacker-news.firebaseio.com/v0"
# Fetch at most this many of the newest job stories per run.
MAX_STORIES = 30
TIMEOUT_SECONDS = 15


def fetch_json(url):
    response = requests.get(url, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def main():
    try:
        story_ids = fetch_json(f"{HN_API}/jobstories.json")
    except requests.RequestException as exc:
        print(f"Could not reach the Hacker News API: {exc}", file=sys.stderr)
        return 1

    new_count = 0
    seen_count = 0

    with connect() as conn:
        with conn.cursor() as cur:
            for story_id in story_ids[:MAX_STORIES]:
                try:
                    item = fetch_json(f"{HN_API}/item/{story_id}.json")
                except requests.RequestException as exc:
                    print(f"Skipping {story_id}: {exc}", file=sys.stderr)
                    continue
                if not item or item.get("deleted") or item.get("dead"):
                    continue

                title = item.get("title") or "(no title)"
                url = item.get("url") or f"https://news.ycombinator.com/item?id={story_id}"
                posted_at = None
                if item.get("time"):
                    posted_at = datetime.fromtimestamp(item["time"], tz=timezone.utc)

                cur.execute(
                    """
                    INSERT INTO jobs (source, external_id, title, url, posted_at)
                    VALUES ('hackernews', %s, %s, %s, %s)
                    ON CONFLICT (source, external_id) DO UPDATE
                        SET last_seen_at = now()
                    RETURNING (xmax = 0) AS inserted
                    """,
                    (str(story_id), title, url, posted_at),
                )
                if cur.fetchone()[0]:
                    new_count += 1
                seen_count += 1
        conn.commit()

    print(f"Checked {seen_count} job stories, {new_count} new.")
    print("Run `python new_today.py` to see what's new.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
