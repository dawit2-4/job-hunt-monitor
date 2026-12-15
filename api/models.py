"""Pydantic v2 response models.

Field names match the real columns in schema.sql,
schema_step2.sql and schema_applications.sql — nothing renamed,
so a response can be compared with the table directly.
"""

from datetime import date, datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict

# The exact statuses allowed by the applications CHECK constraint.
ApplicationStatus = Literal[
    "todo",
    "applied",
    "waiting",
    "rejected",
    "interview",
    "offer",
    "withdrawn",
]


class Job(BaseModel):
    """One row of the jobs table."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    external_id: str
    title: str
    company: str | None = None
    location: str | None = None
    url: str | None = None
    posted_at: datetime | None = None
    first_seen_at: datetime
    last_seen_at: datetime
    is_match: bool | None = None
    match_reason: str | None = None
    deadline: date | None = None


class Application(BaseModel):
    """One row of the applications table. Personal data — the
    /applications route always requires the API key."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int | None = None
    company: str
    role: str
    url: str | None = None
    status: ApplicationStatus
    applied_on: date | None = None
    deadline: date | None = None
    last_reply_on: date | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class Deadline(BaseModel):
    """One row of the deadlines.py UNION: an application deadline
    (status is the application's real status) or a job deadline
    (status is 'not applied')."""

    company: str
    role: str
    deadline: date
    days_left: int
    status: str


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """A page of results. `total` is the full filtered count,
    not the size of this page."""

    total: int
    limit: int
    offset: int
    items: list[T]


class SourceCount(BaseModel):
    """Job counts for one source, all-time and in the period."""

    source: str
    total: int
    new_in_period: int


class Stats(BaseModel):
    """Totals for /stats. `days` echoes the requested window;
    new_in_period counts jobs first seen inside it."""

    days: int
    total_jobs: int
    total_applications: int
    new_in_period: int
    by_source: list[SourceCount]


class Health(BaseModel):
    status: str
