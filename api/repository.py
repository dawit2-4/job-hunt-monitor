"""Data access behind a Protocol, so routes never touch SQL
directly and tests can inject an in-memory fake.

The SQL here deliberately reuses the logic of the existing
query scripts instead of inventing new behaviour:
  * list_new_jobs      -> new_today.py     (first seen in N hours)
  * list_matching_jobs -> matches_today.py (is_match, last N days)
  * list_deadlines     -> deadlines.py     (applications + jobs UNION)
  * list_applications  -> waiting.py       (oldest applied_on first,
                                            NULL dates last)
Every value is a bound parameter; the only string building is
joining fixed WHERE fragments chosen by which filters are set.
"""

from typing import Any, Protocol

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from api.models import Application, Deadline, Job, SourceCount, Stats

JOB_COLUMNS = (
    "id, source, external_id, title, company, location, url, "
    "posted_at, first_seen_at, last_seen_at, is_match, "
    "match_reason, deadline"
)

APPLICATION_COLUMNS = (
    "id, job_id, company, role, url, status, applied_on, "
    "deadline, last_reply_on, notes, created_at, updated_at"
)

# deadlines.py's UNION, unchanged. Kept as one fragment so the
# count query and the page query can never drift apart.
_DEADLINES_UNION = """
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
"""


def _escape_like(text: str) -> str:
    """Escape ILIKE wildcards so `q` is matched literally.

    Without this, q='%' would match every job and q='_' any
    single character. Backslash is the ESCAPE character named
    in the query, so it must be escaped first.
    """
    return (
        text.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


class Repository(Protocol):
    """What the routes need from storage. List methods return
    (total, page) where total is the full filtered count."""

    async def list_jobs(
        self,
        *,
        source: str | None,
        is_match: bool | None,
        q: str | None,
        days: int | None,
        limit: int,
        offset: int,
    ) -> tuple[int, list[Job]]:
        ...

    async def get_job(self, job_id: int) -> Job | None:
        ...

    async def list_new_jobs(
        self, *, hours: int, limit: int, offset: int
    ) -> tuple[int, list[Job]]:
        ...

    async def list_matching_jobs(
        self, *, days: int, limit: int, offset: int
    ) -> tuple[int, list[Job]]:
        ...

    async def list_deadlines(
        self, *, days: int, limit: int, offset: int
    ) -> tuple[int, list[Deadline]]:
        ...

    async def list_applications(
        self, *, status: str, limit: int, offset: int
    ) -> tuple[int, list[Application]]:
        ...

    async def get_stats(self, *, days: int) -> Stats:
        ...


class PostgresRepository:
    """Repository backed by the existing PostgreSQL database,
    through an async connection pool owned by the app lifespan."""

    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def _page(
        self,
        *,
        count_sql: str,
        count_params: list[Any],
        page_sql: str,
        page_params: list[Any],
    ) -> tuple[int, list[dict[str, Any]]]:
        async with self._pool.connection() as conn:
            async with conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(count_sql, count_params)
                count_row = await cur.fetchone()
                total = int(count_row["count"]) if count_row else 0
                await cur.execute(page_sql, page_params)
                rows = await cur.fetchall()
        return total, rows

    async def _jobs_page(
        self, where: str, params: list[Any], limit: int, offset: int
    ) -> tuple[int, list[Job]]:
        total, rows = await self._page(
            count_sql=f"SELECT count(*) AS count FROM jobs {where}",
            count_params=params,
            page_sql=(
                f"SELECT {JOB_COLUMNS} FROM jobs {where} "
                "ORDER BY first_seen_at DESC, id DESC "
                "LIMIT %s OFFSET %s"
            ),
            page_params=[*params, limit, offset],
        )
        return total, [Job(**row) for row in rows]

    async def list_jobs(
        self,
        *,
        source: str | None,
        is_match: bool | None,
        q: str | None,
        days: int | None,
        limit: int,
        offset: int,
    ) -> tuple[int, list[Job]]:
        clauses: list[str] = []
        params: list[Any] = []
        if source is not None:
            clauses.append("source = %s")
            params.append(source)
        if is_match is not None:
            clauses.append("is_match = %s")
            params.append(is_match)
        if q:
            pattern = f"%{_escape_like(q)}%"
            clauses.append(
                "(title ILIKE %s ESCAPE '\\' "
                "OR company ILIKE %s ESCAPE '\\')"
            )
            params.extend([pattern, pattern])
        if days is not None:
            clauses.append(
                "first_seen_at >= now() - (%s || ' days')::interval"
            )
            params.append(days)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return await self._jobs_page(where, params, limit, offset)

    async def get_job(self, job_id: int) -> Job | None:
        async with self._pool.connection() as conn:
            async with conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(
                    f"SELECT {JOB_COLUMNS} FROM jobs WHERE id = %s",
                    (job_id,),
                )
                row = await cur.fetchone()
        return Job(**row) if row else None

    async def list_new_jobs(
        self, *, hours: int, limit: int, offset: int
    ) -> tuple[int, list[Job]]:
        # new_today.py, with its fixed 24 hours parameterised.
        return await self._jobs_page(
            "WHERE first_seen_at >= now() - (%s || ' hours')::interval",
            [hours],
            limit,
            offset,
        )

    async def list_matching_jobs(
        self, *, days: int, limit: int, offset: int
    ) -> tuple[int, list[Job]]:
        # matches_today.py, unchanged.
        return await self._jobs_page(
            "WHERE is_match = TRUE "
            "AND first_seen_at >= now() - (%s || ' days')::interval",
            [days],
            limit,
            offset,
        )

    async def list_deadlines(
        self, *, days: int, limit: int, offset: int
    ) -> tuple[int, list[Deadline]]:
        total, rows = await self._page(
            count_sql=f"SELECT count(*) AS count FROM ({_DEADLINES_UNION}) AS d",
            count_params=[days, days],
            page_sql=(
                f"SELECT company, role, deadline, days_left, status "
                f"FROM ({_DEADLINES_UNION}) AS d "
                "ORDER BY deadline ASC, company ASC, role ASC "
                "LIMIT %s OFFSET %s"
            ),
            page_params=[days, days, limit, offset],
        )
        return total, [Deadline(**row) for row in rows]

    async def list_applications(
        self, *, status: str, limit: int, offset: int
    ) -> tuple[int, list[Application]]:
        # waiting.py ordering, with its fixed status parameterised:
        # longest-waiting first, unknown applied dates last.
        total, rows = await self._page(
            count_sql=(
                "SELECT count(*) AS count FROM applications "
                "WHERE status = %s"
            ),
            count_params=[status],
            page_sql=(
                f"SELECT {APPLICATION_COLUMNS} FROM applications "
                "WHERE status = %s "
                "ORDER BY applied_on ASC NULLS LAST, company ASC, id ASC "
                "LIMIT %s OFFSET %s"
            ),
            page_params=[status, limit, offset],
        )
        return total, [Application(**row) for row in rows]

    async def get_stats(self, *, days: int) -> Stats:
        async with self._pool.connection() as conn:
            async with conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(
                    """
                    SELECT
                        (SELECT count(*) FROM jobs) AS total_jobs,
                        (SELECT count(*) FROM applications)
                            AS total_applications,
                        (SELECT count(*) FROM jobs
                         WHERE first_seen_at >=
                               now() - (%s || ' days')::interval)
                            AS new_in_period
                    """,
                    (days,),
                )
                totals = await cur.fetchone()
                await cur.execute(
                    """
                    SELECT source,
                           count(*) AS total,
                           count(*) FILTER (
                               WHERE first_seen_at >=
                                     now() - (%s || ' days')::interval
                           ) AS new_in_period
                    FROM jobs
                    GROUP BY source
                    ORDER BY source ASC
                    """,
                    (days,),
                )
                by_source = await cur.fetchall()
        assert totals is not None  # aggregate without GROUP BY always returns a row
        return Stats(
            days=days,
            total_jobs=int(totals["total_jobs"]),
            total_applications=int(totals["total_applications"]),
            new_in_period=int(totals["new_in_period"]),
            by_source=[SourceCount(**row) for row in by_source],
        )
