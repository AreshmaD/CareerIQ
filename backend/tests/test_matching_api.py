import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routers import matching as routes


KEY = "a" * 64


@pytest.fixture
def client():

    app = FastAPI()

    app.include_router(
        routes.router,
        prefix="/api/v1",
    )

    app.dependency_overrides[
        routes.get_db
    ] = lambda: object()

    with TestClient(app) as client:

        yield client


def test_matching_status(client, monkeypatch):

    monkeypatch.setattr(
        routes,
        "get_matching_status",
        lambda db, job_id: {
            "allowed": True,
            "job_id": job_id,
            "analysis_mode": "provisional",
            "expected_cache_key": KEY,
            "automatic_matching_allowed": False,
        },
    )

    response = client.get(
        "/api/v1/jobs/101/matching/status"
    )

    assert response.status_code == 200

    assert response.json()["analysis_mode"] == (
        "provisional"
    )


def test_explicit_provisional_request(
    client,
    monkeypatch,
):

    captured = {}

    def fake_match(**kwargs):

        captured.update(kwargs)

        return {
            "analysis_mode": "provisional",
            "automatic_matching_allowed": False,
        }

    monkeypatch.setattr(
        routes,
        "match_job",
        fake_match,
    )

    response = client.post(
        "/api/v1/jobs/101/match",

        json={
            "expected_cache_key": KEY,
            "allow_provisional": True,
        },
    )

    assert response.status_code == 200

    assert captured["allow_provisional"] is True

    assert captured["expected_cache_key"] == KEY


def test_invalid_consent_rejected(client):

    response = client.post(
        "/api/v1/jobs/101/match",

        json={
            "expected_cache_key": KEY,
            "allow_provisional": "true",
        },
    )

    assert response.status_code == 422


def test_missing_cache_key_rejected(client):

    response = client.post(
        "/api/v1/jobs/101/match",

        json={
            "allow_provisional": True,
        },
    )

    assert response.status_code == 422


def test_stale_snapshot_returns_conflict(
    client,
    monkeypatch,
):

    def fake_match(**kwargs):

        raise routes.MatchingStateError(
            "profiles_changed",
            "Matching profiles changed.",
        )

    monkeypatch.setattr(
        routes,
        "match_job",
        fake_match,
    )

    response = client.post(
        "/api/v1/jobs/101/match",

        json={
            "expected_cache_key": KEY,
        },
    )

    assert response.status_code == 409

    assert response.json()["detail"]["code"] == (
        "profiles_changed"
    )


def test_saved_report_not_found(
    client,
    monkeypatch,
):

    monkeypatch.setattr(
        routes,
        "get_saved_match",
        lambda *args, **kwargs: None,
    )

    response = client.get(
        "/api/v1/jobs/101/match"
    )

    assert response.status_code == 404


def test_saved_report_retrieval(
    client,
    monkeypatch,
):

    monkeypatch.setattr(
        routes,
        "get_saved_match",
        lambda *args, **kwargs: {
            "id": 1,
            "cache_hit": True,
        },
    )

    response = client.get(
        "/api/v1/jobs/101/match"
    )

    assert response.status_code == 200

    assert response.json()["cache_hit"] is True