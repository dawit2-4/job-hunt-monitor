"""API tests: pytest + TestClient against the in-memory fake.
No database needed. Run with: python -m pytest tests/test_api.py -v
"""

import pytest
from fastapi.testclient import TestClient

from api.main import create_app, get_repository
from api.repository import _escape_like


def ids(response) -> list[int]:
    return [item["id"] for item in response.json()["items"]]


# --- /health and auth ------------------------------------------------------


def test_health_needs_no_auth(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "path",
    ["/jobs", "/jobs/1", "/jobs/new", "/jobs/matches",
     "/deadlines", "/applications", "/stats"],
)
def test_every_other_route_requires_the_key(client, path):
    assert client.get(path).status_code == 401
    wrong = client.get(path, headers={"X-API-Key": "wrong-key"})
    assert wrong.status_code == 401


def test_correct_key_is_accepted(client, auth):
    assert client.get("/jobs", headers=auth).status_code == 200


def test_app_refuses_to_start_without_api_key(monkeypatch, fake_repo):
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.delenv("ALLOW_NO_AUTH", raising=False)
    with pytest.raises(RuntimeError, match="API_KEY is not set"):
        create_app(repository=fake_repo)


def test_allow_no_auth_is_dev_only_and_applications_stay_locked(
    monkeypatch, fake_repo
):
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.setenv("ALLOW_NO_AUTH", "1")
    with TestClient(create_app(repository=fake_repo)) as dev_client:
        assert dev_client.get("/health").status_code == 200
        assert dev_client.get("/jobs").status_code == 200
        # Personal data: no key configured means no access at all.
        assert dev_client.get("/applications").status_code == 401
        assert (
            dev_client.get(
                "/applications", headers={"X-API-Key": "anything"}
            ).status_code
            == 401
        )


def test_repository_can_be_swapped_with_dependency_overrides(fake_repo, auth):
    app = create_app()
    app.dependency_overrides[get_repository] = lambda: fake_repo
    # No context manager: lifespan (and its pool) never starts.
    response = TestClient(app).get("/jobs", headers=auth)
    assert response.status_code == 200
    assert response.json()["total"] == 5


# --- /jobs -----------------------------------------------------------------


def test_list_jobs_shape_and_order(client, auth):
    response = client.get("/jobs", headers=auth)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 5
    assert body["limit"] == 50
    assert body["offset"] == 0
    # Newest first seen first.
    assert ids(response) == [5, 1, 2, 3, 4]
    job = body["items"][1]
    assert job["title"] == "Junior Software Engineer (Remote, EMEA)"
    assert job["company"] == "Acme"
    assert job["source"] == "hackernews"
    assert job["is_match"] is True


def test_list_jobs_filters(client, auth):
    assert ids(client.get("/jobs?source=ycombinator", headers=auth)) == [2, 3]
    assert ids(client.get("/jobs?is_match=true", headers=auth)) == [5, 1, 3]
    assert ids(client.get("/jobs?is_match=false", headers=auth)) == [2, 4]
    # q searches title and company, case-insensitively.
    assert ids(client.get("/jobs?q=acme", headers=auth)) == [1, 3]
    assert ids(client.get("/jobs?q=FRONTEND", headers=auth)) == [3]
    # days = first seen within N days.
    assert ids(client.get("/jobs?days=1", headers=auth)) == [5, 1, 2]
    assert ids(client.get("/jobs?days=7", headers=auth)) == [5, 1, 2, 3]
    # Filters combine.
    combined = client.get(
        "/jobs?source=hackernews&is_match=true&days=7", headers=auth
    )
    assert ids(combined) == [5, 1]


def test_q_wildcards_are_literal(client, auth):
    # '%' and '_' in q must not act as ILIKE wildcards.
    assert ids(client.get("/jobs?q=100%25", headers=auth)) == [5]
    assert ids(client.get("/jobs?q=_", headers=auth)) == [5]
    assert _escape_like(r"100%_a\b") == r"100\%\_a\\b"


def test_pagination(client, auth):
    page = client.get("/jobs?limit=2&offset=2", headers=auth)
    assert page.json()["total"] == 5
    assert page.json()["limit"] == 2
    assert page.json()["offset"] == 2
    assert ids(page) == [2, 3]

    beyond = client.get("/jobs?limit=2&offset=10", headers=auth)
    assert beyond.json()["total"] == 5
    assert beyond.json()["items"] == []


@pytest.mark.parametrize(
    "path",
    [
        "/jobs?limit=0",
        "/jobs?limit=101",
        "/jobs?offset=-1",
        "/jobs?days=0",
        "/jobs/new?hours=0",
        "/jobs/matches?days=0",
        "/deadlines?days=-1",
        "/applications?status=bogus",
        "/stats?days=0",
    ],
)
def test_out_of_bounds_params_return_422(client, auth, path):
    assert client.get(path, headers=auth).status_code == 422


def test_get_job_and_404(client, auth):
    response = client.get("/jobs/3", headers=auth)
    assert response.status_code == 200
    assert response.json()["company"] == "Acme Labs"

    missing = client.get("/jobs/9999", headers=auth)
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Job not found"


# --- /jobs/new and /jobs/matches -------------------------------------------


def test_new_jobs(client, auth):
    assert ids(client.get("/jobs/new", headers=auth)) == [5, 1, 2]
    assert ids(client.get("/jobs/new?hours=2", headers=auth)) == [5, 1]
    assert ids(client.get("/jobs/new?hours=96", headers=auth)) == [5, 1, 2, 3]


def test_matching_jobs(client, auth):
    assert ids(client.get("/jobs/matches", headers=auth)) == [5, 1, 3]
    assert ids(client.get("/jobs/matches?days=1", headers=auth)) == [5, 1]


# --- /deadlines ------------------------------------------------------------


def test_deadlines(client, auth):
    response = client.get("/deadlines", headers=auth)
    assert response.status_code == 200
    items = response.json()["items"]
    # Soonest first; the job deadline is labelled 'not applied',
    # exactly like deadlines.py.
    assert [(i["company"], i["days_left"], i["status"]) for i in items] == [
        ("Soon Co", 2, "todo"),
        ("Acme", 5, "not applied"),
        ("Todo Co", 7, "todo"),
    ]
    narrow = client.get("/deadlines?days=3", headers=auth)
    assert [i["company"] for i in narrow.json()["items"]] == ["Soon Co"]


# --- /applications ---------------------------------------------------------


def test_applications_defaults_to_waiting_like_waiting_py(client, auth):
    response = client.get("/applications", headers=auth)
    assert response.status_code == 200
    # Longest waiting first, unknown applied date last.
    assert ids(response) == [1, 3, 2]
    assert all(
        item["status"] == "waiting" for item in response.json()["items"]
    )


def test_applications_status_filter(client, auth):
    assert ids(client.get("/applications?status=rejected", headers=auth)) == [4]
    # All todo rows have unknown applied dates: company order.
    assert ids(client.get("/applications?status=todo", headers=auth)) == [7, 6, 5]
    assert ids(client.get("/applications?status=offer", headers=auth)) == []


# --- /stats ----------------------------------------------------------------


def test_stats(client, auth):
    response = client.get("/stats?days=7", headers=auth)
    assert response.status_code == 200
    assert response.json() == {
        "days": 7,
        "total_jobs": 5,
        "total_applications": 7,
        "new_in_period": 4,
        "by_source": [
            {"source": "hackernews", "total": 3, "new_in_period": 2},
            {"source": "ycombinator", "total": 2, "new_in_period": 2},
        ],
    }
