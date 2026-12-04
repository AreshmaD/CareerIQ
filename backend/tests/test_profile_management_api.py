from unittest.mock import Mock

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.database import get_db

from app.routers import profiles

from app.services.profile_readiness import (
    ProfileReadiness,
)

from app.services.active_resume import (
    ActiveResumeStateError,
)


BASE_URL = "/api/v1/profiles"


# ==================================================
# 1. TEST FIXTURE
# ==================================================


@pytest.fixture
def api():

    app = FastAPI()

    app.include_router(
        profiles.router,
        prefix="/api/v1",
    )

    db = Mock()

    app.dependency_overrides[get_db] = (
        lambda: db
    )

    with TestClient(app) as client:

        yield client, db


# ==================================================
# 2. ACTIVE RESUME RETRIEVAL
# ==================================================


@pytest.mark.parametrize(
    "resume_id",
    [None, 2],
)
def test_get_active_resume(
    api,
    monkeypatch,
    resume_id,
):

    client, db = api

    loader = Mock(
        return_value=resume_id,
    )

    monkeypatch.setattr(
        profiles,
        "get_active_resume_id",
        loader,
    )

    response = client.get(
        f"{BASE_URL}/active-resume"
    )

    assert response.status_code == 200

    assert response.json() == {
        "resume_id": resume_id,
    }

    loader.assert_called_once_with(db)


# ==================================================
# 3. SELECT ACTIVE RESUME
# ==================================================


def test_select_active_resume(
    api,
    monkeypatch,
):

    client, db = api

    setter = Mock(
        return_value=2,
    )

    monkeypatch.setattr(
        profiles,
        "set_active_resume",
        setter,
    )

    response = client.put(
        f"{BASE_URL}/active-resume",
        json={"resume_id": 2},
    )

    assert response.status_code == 200

    assert response.json() == {
        "resume_id": 2,
    }

    setter.assert_called_once_with(db, 2)


# ==================================================
# 4. INVALID RESUME IDS
# ==================================================


@pytest.mark.parametrize(
    "resume_id",
    [0, -1, "1", True],
)
def test_invalid_resume_id(
    api,
    monkeypatch,
    resume_id,
):

    client, db = api

    setter = Mock()

    monkeypatch.setattr(
        profiles,
        "set_active_resume",
        setter,
    )

    response = client.put(
        f"{BASE_URL}/active-resume",
        json={"resume_id": resume_id},
    )

    assert response.status_code == 422

    setter.assert_not_called()


# ==================================================
# 5. NONEXISTENT RESUME
# ==================================================


def test_resume_not_found(
    api,
    monkeypatch,
):

    client, db = api

    setter = Mock(
        side_effect=ActiveResumeStateError(
            "resume_not_found",
            "The selected resume does not exist.",
        )
    )

    monkeypatch.setattr(
        profiles,
        "set_active_resume",
        setter,
    )

    response = client.put(
        f"{BASE_URL}/active-resume",
        json={"resume_id": 999},
    )

    assert response.status_code == 404

    assert (
        response.json()["detail"]["code"]
        == "resume_not_found"
    )


# ==================================================
# 6. CLEAR ACTIVE RESUME
# ==================================================


def test_clear_active_resume(
    api,
    monkeypatch,
):

    client, db = api

    clearer = Mock()

    monkeypatch.setattr(
        profiles,
        "clear_active_resume",
        clearer,
    )

    response = client.delete(
        f"{BASE_URL}/active-resume"
    )

    assert response.status_code == 200

    assert response.json() == {
        "resume_id": None,
    }

    clearer.assert_called_once_with(db)


# ==================================================
# 7. VERIFIED PROFILE READINESS
# ==================================================


@pytest.mark.parametrize(
    "profile_type, resource",
    [
        ("resume", "resumes"),
        ("job", "jobs"),
    ],
)
def test_verified_profile_readiness(
    api,
    monkeypatch,
    profile_type,
    resource,
):

    client, db = api

    readiness = ProfileReadiness(
        profile_type=profile_type,
        source_id=1,
        profile_id=10,
        status="verified",
    )

    loader = Mock(
        return_value=readiness,
    )

    monkeypatch.setattr(
        profiles,
        f"get_{profile_type}_readiness",
        loader,
    )

    response = client.get(
        f"{BASE_URL}/{resource}/1/readiness"
    )

    assert response.status_code == 200

    body = response.json()

    assert body["profile_type"] == profile_type

    assert body["source_id"] == 1

    assert body["profile_id"] == 10

    assert body["status"] == "verified"

    assert body["is_verified"] is True

    assert body["requires_review"] is False

    assert (
        body["automatic_matching_allowed"]
        is False
    )

    loader.assert_called_once_with(db, 1)


# ==================================================
# 8. NON-VERIFIED PROFILE STATES
# ==================================================


@pytest.mark.parametrize(
    "status, reason",
    [
        ("missing", "profile_not_found"),
        ("stale", "stale_profile"),
        (
            "review_required",
            "verification_requires_review",
        ),
    ],
)
def test_non_verified_readiness(
    api,
    monkeypatch,
    status,
    reason,
):

    client, db = api

    readiness = ProfileReadiness(
        profile_type="job",
        source_id=5,
        status=status,
        reason=reason,
    )

    monkeypatch.setattr(
        profiles,
        "get_job_readiness",
        Mock(return_value=readiness),
    )

    response = client.get(
        f"{BASE_URL}/jobs/5/readiness"
    )

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == status

    assert body["reason"] == reason

    assert body["is_verified"] is False

    assert body["requires_review"] == (
        status == "review_required"
    )

    assert (
        body["automatic_matching_allowed"]
        is False
    )

def test_matching_readiness_endpoint(
    api,
    monkeypatch,
):

    from app.services.matching_readiness import (
        MatchingReadiness,
    )

    client, db = api

    resume = ProfileReadiness(
        profile_type="resume",
        source_id=2,
        profile_id=10,
        status="verified",
    )

    job = ProfileReadiness(
        profile_type="job",
        source_id=5,
        profile_id=20,
        status="verified",
    )

    result = MatchingReadiness(
        job_id=5,
        active_resume_id=2,
        resume_readiness=resume,
        job_readiness=job,
        blockers=(),
    )

    loader = Mock(return_value=result)

    monkeypatch.setattr(
        profiles,
        "get_matching_readiness",
        loader,
    )

    response = client.get(
        f"{BASE_URL}/jobs/5/matching-readiness"
    )

    assert response.status_code == 200

    body = response.json()

    assert body["job_id"] == 5

    assert body["active_resume_id"] == 2

    assert body["profiles_ready"] is True

    assert body["blockers"] == []

    assert body["automatic_matching_allowed"] is False

    assert (
        body["resume_readiness"]["status"]
        == "verified"
    )

    assert (
        body["job_readiness"]["status"]
        == "verified"
    )

    loader.assert_called_once_with(db, 5)