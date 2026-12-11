"""Show applications waiting longest with no reply — who to follow up.

"Waiting" means status = 'waiting'. Ordered by applied date, oldest
first, so the application that has been silent longest is on top.
Applications with an unknown applied date are listed last, with the
wait shown as "unknown" — the date was never invented.

Usage:
    python waiting.py
"""

from datetime import date

from db import connect

QUERY = """
SELECT company, role, applied_on, last_reply_on, notes
FROM applications
WHERE status = 'waiting'
ORDER BY applied_on ASC NULLS LAST, company ASC;
"""


def main():
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(QUERY)
            rows = cur.fetchall()

    if not rows:
        print("Nothing waiting — no application is stuck without a reply.")
        return

    today = date.today()
    print(f"{len(rows)} application(s) waiting for a reply (longest wait first):\n")
    for company, role, applied_on, last_reply_on, _notes in rows:
        if applied_on is None:
            wait = "applied date unknown"
        else:
            days = (today - applied_on).days
            wait = f"waiting {days} day(s) since {applied_on}"
        reply = f", last reply {last_reply_on}" if last_reply_on else ""
        print(f"- {company}: {role} — {wait}{reply}")
    print()


if __name__ == "__main__":
    main()
