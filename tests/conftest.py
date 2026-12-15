"""In-memory fake repository + TestClient fixtures.

The fake mirrors the SQL semantics of PostgresRepository
(filtering, ordering, pagination) over fixed rows whose dates
are relative to now, so the API tests need no database and
never go stale.
"""

from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from api.models import Application, Deadline, Job, SourceCount, Stats

NOW = datetime.now(timezone.utc)
TODAY = date.today()


def _job(**overrides: object) -> Job:
    fields: dict[str, object] = {
        "id": 0,
        "source": "hackernews",
        "external_id": "ext",
        "title": "Software Engineer",
        "company": None,
        "location": None,
        "url": "https://example.com/job",
        "posted_at": NOW - timedelta(days=1),
        "first_seen_at": NOW,
        "last_seen_at": NOW,
        "is_match": False,
        "match_reason": "no junior signal in the title",
        "deadline": None,
    }
    fields.update(overrides)
    return Job(**fields)  # type: ignore[arg-type]


def _application(**overrides: object) -> Application:
    fields: dict[str, object] = {
        "id": 0,
        "job_id": None,
        "company": "Example Corp",
        "role": "Junior Software Engineer",
        "url": None,
        "status": "waiting",
        "applied_on": None,
        "deadline": None,
        "last_reply_on": None,
        "notes": None,
        "created_at": NOW,
        "updated_at": NOW,
    }
    fields.update(overrides)
    return Application(**fields)  # type: ignore[arg-type]


JOBS: list[Job] = [
    _job(
        id=1,
        external_id="hn-1",
        title="Junior Software Engineer (Remote, EMEA)",
        company="Acme",
        location="Remote",
        is_match=True,
        match_reason="junior + remote/EMEA",
        first_seen_at=NOW - timedelta(hours=1),
        deadline=TODAY + timedelta(days=5),
    ),
    _job(
        id=2,
        source="ycombinator",
        external_id="yc-2",
        title="Senior Staff Engineer",
        company="Beta",
        is_match=False,
        match_reason="looks senior (matched 'senior')",
        first_seen_at=NOW - timedelta(hours=3),
    ),
    _job(
        id=3,
        source="ycombinator",
        external_id="yc-3",
        title="Junior Frontend Developer (Remote)",
        company="Acme Labs",
        is_match=True,
        match_reason="junior + remote/EMEA",
        first_seen_at=NOW - timedelta(days=3),
    ),
    _job(
        id=4,
        external_id="hn-4",
        title="Backend Engineer",
        company=None,
        is_match=False,
        first_seen_at=NOW - timedelta(days=30),
    ),
    _job(
        id=5,
        external_id="hn-5",
        title="100%_Coverage Junior Engineer (Remote)",
        company="Percent Co",
        is_match=True,
        match_reason="junior + remote/EMEA",
        first_seen_at=NOW - timedelta(minutes=10),
    ),
]

APPLICATIONS: list[Application] = [
    _application(
        id=1, company="Example Corp", status="waiting",
        applied_on=TODAY - timedelta(days=20),
    ),
    _application(
        id=2, company="Sample Labs", status="waiting", applied_on=None,
    ),
    _application(
        id=3, company="Demo Systems", status="waiting",
        applied_on=TODAY - timedelta(days=5),
    ),
    _application(
        id=4, company="Rejected Co", status="rejected",
        applied_on=TODAY - timedelta(days=40),
    ),
    _application(
        id=5, company="Todo Co", status="todo",
        deadline=TODAY + timedelta(days=7),
    ),
    _application(
        id=6, company="Soon Co", status="todo",
        deadline=TODAY + timedelta(days=2),
    ),
    _application(
        id=7, company="Far Co", status="todo",
        deadline=TODAY + timedelta(days=60),
    ),
]


def _page(items: list, limit: int, offset: int) -> tuple[int, list]:
    return len(items), items[offset : offset + limit]


def _jobs_sorted(jobs: list[Job]) -> list[Job]:
    return sorted(jobs, key=lambda j: (j.first_seen_at, j.id), reverse=True)


class FakeRepository:
    """Same contract as PostgresRepository, over the rows above."""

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
        jobs = list(JOBS)
        if source is not None:
            jobs = [j for j in jobs if j.source == source]
        if is_match is not None:
            jobs = [j for j in jobs if j.is_match is is_match]
        if q:
            needle = q.lower()
            jobs = [
                j
                for j in jobs
                if needle in j.title.lower()
                or (j.company is not None and needle in j.company.lower())
            ]
        if days is not None:
            cutoff = datetime.now(timezone.utc) - timedelta(days=days)
            jobs = [j for j in jobs if j.first_seen_at >= cutoff]
        return _page(_jobs_sorted(jobs), limit, offset)

    async def get_job(self, job_id: int) -> Job | None:
        return next((j for j in JOBS if j.id == job_id), None)

    async def list_new_jobs(
        self, *, hours: int, limit: int, offset: int
    ) -> tuple[int, list[Job]]:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        jobs = [j for j in JOBS if j.first_seen_at >= cutoff]
        return _page(_jobs_sorted(jobs), limit, offset)

    async def list_matching_jobs(
        self, *, days: int, limit: int, offset: int
    ) -> tuple[int, list[Job]]:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        jobs = [
            j for j in JOBS if j.is_match and j.first_seen_at >= cutoff
        ]
        return _page(_jobs_sorted(jobs), limit, offset)

    async def list_deadlines(
        self, *, days: int, limit: int, offset: int
    ) -> tuple[int, list[Deadline]]:
        horizon = TODAY + timedelta(days=days)
        rows = [
            Deadline(
                company=a.company,
                role=a.role,
                deadline=a.deadline,
                days_left=(a.deadline - TODAY).days,
                status=a.status,
            )
            for a in APPLICATIONS
            if a.deadline is not None and TODAY <= a.deadline <= horizon
        ]
        rows += [
            Deadline(
                company=j.company or j.source,
                role=j.title,
                deadline=j.deadline,
                days_left=(j.deadline - TODAY).days,
                status="not applied",
            )
            for j in JOBS
            if j.deadline is not None and TODAY <= j.deadline <= horizon
        ]
        rows.sort(key=lambda d: (d.deadline, d.company, d.role))
        return _page(rows, limit, offset)

    async def list_applications(
        self, *, status: str, limit: int, offset: int
    ) -> tuple[int, list[Application]]:
        rows = [a for a in APPLICATIONS if a.status == status]
        rows.sort(
            key=lambda a: (
                a.applied_on is None,
                a.applied_on or date.max,
                a.company,
                a.id,
            )
        )
        return _page(rows, limit, offset)

    async def get_stats(self, *, days: int) -> Stats:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        sources = sorted({j.source for j in JOBS})
        return Stats(
            days=days,
            total_jobs=len(JOBS),
            total_applications=len(APPLICATIONS),
            new_in_period=sum(1 for j in JOBS if j.first_seen_at >= cutoff),
            by_source=[
                SourceCount(
                    source=source,
                    total=sum(1 for j in JOBS if j.source == source),
                    new_in_period=sum(
                        1
                        for j in JOBS
                        if j.source == source and j.first_seen_at >= cutoff
                    ),
                )
                for source in sources
            ],
        )


@pytest.fixture
def fake_repo() -> FakeRepository:
    return FakeRepository()


@pytest.fixture
def client(fake_repo: FakeRepository) -> TestClient:
    with TestClient(create_app(repository=fake_repo)) as test_client:
        yield test_client


@pytest.fixture
def auth() -> dict[str, str]:
    return {"X-API-Key": "test-api-key"}
