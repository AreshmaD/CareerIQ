from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.profile_review_models import ProfileReview

from app.services import profile_review as service


@pytest.fixture
def db():

    engine = create_engine("sqlite:///:memory:")

    ProfileReview.__table__.create(engine)

    with Session(engine) as session:
        yield session

    engine.dispose()


@pytest.fixture
def record(monkeypatch):

    profile = SimpleNamespace(
        id=10,
        cache_key="cache-version-1",
        parsed_at=datetime(
            2026, 12, 4,
            tzinfo=timezone.utc,
        ),
        profile_json={
            "skills": ["Python", "SQL"],
        },
        verification_json={
            "issues": [
                {
                    "code": "claim_not_supported",
                }
            ]
        },
        verification_status="review_required",
    )

    monkeypatch.setattr(
        service,
        "load_current_profile",
        lambda *args: profile,
    )

    return profile


def acknowledge(db, profile_type="resume"):

    current = service.get_review_status(
        db,
        profile_type,
        1,
    )

    return service.acknowledge_review(
        db=db,
        profile_type=profile_type,
        source_id=1,
        expected_fingerprint=(
            current["profile_fingerprint"]
        ),
        acknowledged=True,
        notes="Reviewed source evidence.",
    )


def test_review_initially_pending(db, record):

    result = service.get_review_status(
        db, "resume", 1
    )

    assert result["human_review_status"] == "pending"

    assert result["review"] is None

    assert not result["automatic_matching_allowed"]


@pytest.mark.parametrize(
    "profile_type",
    ["resume", "job"],
)
def test_acknowledge_profile(
    db,
    record,
    profile_type,
):

    result = acknowledge(db, profile_type)

    assert (
        result["human_review_status"]
        == "acknowledged"
    )

    assert (
        result["verification_status"]
        == "review_required"
    )

    assert not result["automatic_matching_allowed"]

    assert result["review"]["notes"] == (
        "Reviewed source evidence."
    )

    assert record.verification_status == (
        "review_required"
    )

    assert len(result["issues"]) == 1


def test_duplicate_review_is_idempotent(
    db,
    record,
):

    first = acknowledge(db)
    second = acknowledge(db)

    assert (
        first["review"]["id"]
        == second["review"]["id"]
    )

    history = service.get_review_history(
        db, "resume", 1
    )

    assert len(history) == 1


def test_profile_change_invalidates_review(
    db,
    record,
):

    original = acknowledge(db)

    record.cache_key = "cache-version-2"

    current = service.get_review_status(
        db, "resume", 1
    )

    assert (
        current["human_review_status"]
        == "pending"
    )

    assert current["review"] is None

    assert (
        current["profile_fingerprint"]
        != original["profile_fingerprint"]
    )

    history = service.get_review_history(
        db, "resume", 1
    )

    assert len(history) == 1


def test_stale_fingerprint_rejected(
    db,
    record,
):

    current = service.get_review_status(
        db, "resume", 1
    )

    record.profile_json = {
        "skills": ["Python"],
    }

    with pytest.raises(
        service.ReviewStateError
    ) as exc:

        service.acknowledge_review(
            db=db,
            profile_type="resume",
            source_id=1,
            expected_fingerprint=(
                current["profile_fingerprint"]
            ),
            acknowledged=True,
        )

    assert exc.value.code == "profile_changed"

    assert service.get_review_history(
        db, "resume", 1
    ) == []


def test_explicit_acknowledgement_required(
    db,
    record,
):

    current = service.get_review_status(
        db, "resume", 1
    )

    with pytest.raises(
        service.ReviewStateError
    ) as exc:

        service.acknowledge_review(
            db=db,
            profile_type="resume",
            source_id=1,
            expected_fingerprint=(
                current["profile_fingerprint"]
            ),
            acknowledged=False,
        )

    assert exc.value.code == (
        "acknowledgement_required"
    )


def test_verified_profile_needs_no_review(
    db,
    record,
):

    record.verification_status = "ok"
    record.verification_json = {"issues": []}

    result = service.get_review_status(
        db, "resume", 1
    )

    assert (
        result["human_review_status"]
        == "not_required"
    )

    with pytest.raises(
        service.ReviewStateError
    ) as exc:

        acknowledge(db)

    assert exc.value.code == (
        "review_not_available"
    )


def test_resume_and_job_reviews_are_independent(
    db,
    record,
):

    acknowledge(db, "resume")

    job = service.get_review_status(
        db, "job", 1
    )

    assert job["human_review_status"] == "pending"

    assert job["review"] is None