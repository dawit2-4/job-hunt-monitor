"""Show jobs first seen in the last 24 hours — the "what's new" query.

Usage:
    python new_today.py
"""

from db import connect

QUERY = """
SELECT title, url, posted_at, first_seen_at
FROM jobs
WHERE first_seen_at >= now() - interval '24 hours'
ORDER BY first_seen_at DESC;
"""


def main():
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(QUERY)
            rows = cur.fetchall()

    if not rows:
        print("Nothing new in the last 24 hours.")
        print("Run `python crawler.py` first, or check back tomorrow.")
        return

    print(f"{len(rows)} new job(s) in the last 24 hours:\n")
    for title, url, posted_at, first_seen_at in rows:
        posted = posted_at.strftime("%Y-%m-%d") if posted_at else "unknown date"
        print(f"- {title}")
        print(f"  posted {posted} | {url or '(no link)'}")
        print()


if __name__ == "__main__":
    main()
