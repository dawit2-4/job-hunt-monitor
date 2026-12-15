"""Opt-in integration test against a real database.

Skipped unless BOTH are set, so a stray DATABASE_URL in your
shell can never make the normal test run touch a real database:

    $env:RUN_INTEGRATION_TESTS = "1"
    $env:DATABASE_URL = "postgresql://postgres:<your-password>@localhost:5436/jobhunt"
    python -m pytest tests/test_integration.py -m integration -v

The schema must already exist (schema.sql, schema_step2.sql,
schema_applications.sql). This only reads.
"""

import os

import pytest
from fastapi.testclient import TestClient

from api.main import create_app

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("RUN_INTEGRATION_TESTS") != "1"
        or not os.environ.get("DATABASE_URL"),
        reason="set RUN_INTEGRATION_TESTS=1 and DATABASE_URL to run",
    ),
]


def test_api_against_real_database():
    # API_KEY is set to the test key by the root conftest.
    headers = {"X-API-Key": os.environ["API_KEY"]}
    with TestClient(create_app()) as client:
        assert client.get("/health").json() == {"status": "ok"}

        jobs = client.get("/jobs?limit=1", headers=headers)
        assert jobs.status_code == 200
        body = jobs.json()
        assert body["limit"] == 1
        assert body["total"] >= len(body["items"])

        stats = client.get("/stats?days=7", headers=headers)
        assert stats.status_code == 200
        assert stats.json()["total_jobs"] == body["total"]
