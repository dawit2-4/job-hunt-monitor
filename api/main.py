"""FastAPI app: read-only GET endpoints over the existing
Job Hunt Monitor database. The crawlers and filter are untouched;
this service only reads what they stored.

Run locally:
    $env:DATABASE_URL = "postgresql://postgres:<your-password>@localhost:5436/jobhunt"
    $env:API_KEY = "<a long random value>"
    uvicorn api.main:app --reload

The async connection pool is created in the lifespan, from the
same DATABASE_URL the rest of the repo uses. Tests inject an
in-memory fake repository instead, so they need no database.
"""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from psycopg_pool import AsyncConnectionPool

from api.auth import (
    require_api_key,
    require_api_key_always,
    validate_auth_config,
)
from api.models import (
    Application,
    ApplicationStatus,
    Deadline,
    Health,
    Job,
    Page,
    Stats,
)
from api.repository import PostgresRepository, Repository

# Pagination is bounded on every list endpoint: limit 1..100
# (default 50), offset >= 0. Out-of-range values return 422.
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
Days = Annotated[int, Query(ge=1, le=3650)]
Hours = Annotated[int, Query(ge=1, le=87600)]


def get_repository(request: Request) -> Repository:
    """Dependency: the repository created by the lifespan, or
    the fake injected by tests via dependency_overrides /
    create_app(repository=...)."""
    repository = getattr(request.app.state, "repository", None)
    if repository is None:
        raise HTTPException(status_code=503, detail="Database not ready")
    return repository


Repo = Annotated[Repository, Depends(get_repository)]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    if getattr(app.state, "repository", None) is not None:
        # A repository was injected (tests): no pool needed.
        yield
        return
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is not set. Set it to the same "
            "PostgreSQL connection the crawlers use, e.g. "
            "postgresql://postgres:<your-password>@localhost:5436/jobhunt"
        )
    pool = AsyncConnectionPool(
        conninfo=database_url, min_size=1, max_size=10, open=False
    )
    await pool.open()
    await pool.wait()
    app.state.pool = pool
    app.state.repository = PostgresRepository(pool)
    try:
        yield
    finally:
        await pool.close()
        app.state.repository = None


def create_app(repository: Repository | None = None) -> FastAPI:
    """App factory. Refuses to build (so uvicorn refuses to
    start) when API_KEY is unset and ALLOW_NO_AUTH is not 1."""
    validate_auth_config()
    app = FastAPI(
        title="Job Hunt Monitor API",
        description=(
            "Read-only view of the jobs and applications the "
            "crawlers stored. Every route except /health "
            "requires the X-API-Key header."
        ),
        lifespan=lifespan,
    )
    app.state.repository = repository

    @app.get("/health", response_model=Health, tags=["meta"])
    async def health() -> Health:
        return Health(status="ok")

    @app.get(
        "/jobs",
        response_model=Page[Job],
        dependencies=[Depends(require_api_key)],
        tags=["jobs"],
    )
    async def list_jobs(
        repo: Repo,
        source: str | None = None,
        is_match: bool | None = None,
        q: Annotated[str | None, Query(max_length=200)] = None,
        days: Annotated[int | None, Query(ge=1, le=3650)] = None,
        limit: Limit = 50,
        offset: Offset = 0,
    ) -> Page[Job]:
        """Jobs, newest first seen first. `q` matches title or
        company (case-insensitive, wildcards escaped); `days`
        keeps only jobs first seen within that many days."""
        total, items = await repo.list_jobs(
            source=source,
            is_match=is_match,
            q=q,
            days=days,
            limit=limit,
            offset=offset,
        )
        return Page(total=total, limit=limit, offset=offset, items=items)

    # /jobs/new and /jobs/matches are declared before
    # /jobs/{job_id} so "new"/"matches" are never read as an id.
    @app.get(
        "/jobs/new",
        response_model=Page[Job],
        dependencies=[Depends(require_api_key)],
        tags=["jobs"],
    )
    async def new_jobs(
        repo: Repo, hours: Hours = 24, limit: Limit = 50, offset: Offset = 0
    ) -> Page[Job]:
        """Jobs first seen in the last `hours` hours (new_today.py)."""
        total, items = await repo.list_new_jobs(
            hours=hours, limit=limit, offset=offset
        )
        return Page(total=total, limit=limit, offset=offset, items=items)

    @app.get(
        "/jobs/matches",
        response_model=Page[Job],
        dependencies=[Depends(require_api_key)],
        tags=["jobs"],
    )
    async def matching_jobs(
        repo: Repo, days: Days = 7, limit: Limit = 50, offset: Offset = 0
    ) -> Page[Job]:
        """Matching jobs first seen in the last `days` days
        (matches_today.py)."""
        total, items = await repo.list_matching_jobs(
            days=days, limit=limit, offset=offset
        )
        return Page(total=total, limit=limit, offset=offset, items=items)

    @app.get(
        "/jobs/{job_id}",
        response_model=Job,
        dependencies=[Depends(require_api_key)],
        tags=["jobs"],
    )
    async def get_job(repo: Repo, job_id: int) -> Job:
        job = await repo.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return job

    @app.get(
        "/deadlines",
        response_model=Page[Deadline],
        dependencies=[Depends(require_api_key)],
        tags=["deadlines"],
    )
    async def deadlines(
        repo: Repo, days: Days = 14, limit: Limit = 50, offset: Offset = 0
    ) -> Page[Deadline]:
        """Application and job deadlines closing within `days`
        days, soonest first (deadlines.py)."""
        total, items = await repo.list_deadlines(
            days=days, limit=limit, offset=offset
        )
        return Page(total=total, limit=limit, offset=offset, items=items)

    @app.get(
        "/applications",
        response_model=Page[Application],
        dependencies=[Depends(require_api_key_always)],
        tags=["applications"],
    )
    async def applications(
        repo: Repo,
        status: ApplicationStatus | None = None,
        limit: Limit = 50,
        offset: Offset = 0,
    ) -> Page[Application]:
        """Applications by status, longest-waiting first with
        unknown applied dates last (waiting.py). Without a
        `status` filter this is exactly waiting.py:
        status='waiting'. Always requires the API key."""
        total, items = await repo.list_applications(
            status=status or "waiting", limit=limit, offset=offset
        )
        return Page(total=total, limit=limit, offset=offset, items=items)

    @app.get(
        "/stats",
        response_model=Stats,
        dependencies=[Depends(require_api_key)],
        tags=["meta"],
    )
    async def stats(repo: Repo, days: Days = 7) -> Stats:
        """Totals, jobs first seen in the last `days` days, and
        counts per source."""
        return await repo.get_stats(days=days)

    return app


app = create_app()
