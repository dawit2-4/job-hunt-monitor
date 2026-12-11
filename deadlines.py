"""Show deadlines closing soon — roles to act on before they shut.

Reads deadlines from two places:
  * applications with a deadline (Barclays, Optiver, Revolut, ...)
  * jobs with a deadline (none yet — the column exists for later)

Usage:
    python deadlines.py            # closing in the next 14 days
    python deadlines.py --days 30  # closing in the next 30 days
"""

import argparse

from db import connect

QUERY = """
SELECT company, role, deadline,
       (deadline - CURRENT_DATE) AS days_left, status
FROM applications
WHERE deadline IS NOT NULL
  AND deadline >= CURRENT_DATE
  AND deadline <= CURRENT_DATE + (%s || ' days')::interval
UNION ALL
SELECT COALESCE(company, source) AS company, title AS role, deadline,
       (deadline - CURRENT_DATE) AS days_left, 'not applied' AS status
FROM jobs
WHERE deadline IS NOT NULL
  AND deadline >= CURRENT_DATE
  AND deadline <= CURRENT_DATE + (%s || ' days')::interval
ORDER BY deadline ASC;
"""


def main():
    parser = argparse.ArgumentParser(description="Show deadlines closing soon.")
    parser.add_argument("--days", type=int, default=14,
                        help="look ahead this many days (default: 14)")
    args = parser.parse_args()

    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(QUERY, (args.days, args.days))
            rows = cur.fetchall()

    if not rows:
        print(f"Nothing closing in the next {args.days} days.")
        return

    print(f"Closing in the next {args.days} days:\n")
    for company, role, deadline, days_left, status in rows:
        when = "today" if days_left == 0 else f"in {days_left} day(s)"
        print(f"- {deadline} ({when}) — {company}: {role} [{status}]")
    print()


if __name__ == "__main__":
    main()
