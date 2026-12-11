"""Show only the matching jobs — junior + remote/EMEA (or sponsorship).

Step 2 companion to new_today.py: instead of every job seen recently,
this prints only the ones filter.py judged a match.

Usage:
    python matches_today.py            # matches first seen in the last 24 hours
    python matches_today.py --days 7   # matches first seen in the last 7 days
"""

import argparse

from db import connect

QUERY = """
SELECT title, company, location, url, match_reason, first_seen_at
FROM jobs
WHERE is_match = TRUE
  AND first_seen_at >= now() - (%s || ' days')::interval
ORDER BY first_seen_at DESC;
"""


def main():
    parser = argparse.ArgumentParser(description="Show matching jobs seen recently.")
    parser.add_argument("--days", type=int, default=1,
                        help="look back this many days (default: 1)")
    args = parser.parse_args()

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(QUERY, (args.days,))
            rows = cur.fetchall()

    if not rows:
        print(f"No matching jobs in the last {args.days} day(s).")
        print("Run `python crawler.py` and `python crawler_html.py` first,")
        print("or widen the window: `python matches_today.py --days 7`")
        return

    print(f"{len(rows)} matching job(s) in the last {args.days} day(s):\n")
    for title, company, location, url, reason, _seen in rows:
        where = " | ".join(part for part in (company, location) if part)
        print(f"- {title}")
        if where:
            print(f"  {where}")
        print(f"  why: {reason or 'match'}")
        print(f"  {url or '(no link)'}")
        print()


if __name__ == "__main__":
    main()
