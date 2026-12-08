from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import Job, ResumeDocument

from app.profile_match_models import ProfileMatch

from app.services import profile_matching as service


class FakeEmbeddingClient:

    model = "test-embedding-model"


@pytest.fixture
def db():

    engine = create_engine(
        "sqlite:///:memory:"
    )

    # Minimal parent tables for isolated
    # matching persistence tests.

    with engine.begin() as connection:

        connection.exec_driver_sql(
            "PRAGMA foreign_keys = ON"
        )

        connection.exec_driver_sql(
            f"CREATE TABLE "
            f"{ResumeDocument.__tablename__} "
            "(id INTEGER PRIMARY KEY)"
        )

        connection.exec_driver_sql(
            f"CREATE TABLE "
            f"{Job.__tablename__} "
            "(id INTEGER PRIMARY KEY)"
        )

        connection.exec_driver_sql(
            f"INSERT INTO "
            f"{ResumeDocument.__tablename__} "
            "(id) VALUES (1), (2)"
        )

        connection.exec_driver_sql(
            f"INSERT INTO "
            f"{Job.__tablename__} "
            "(id) VALUES (101)"
        )

    ProfileMatch.__table__.create(engine)

    with Session(engine) as session:

        yield session

    engine.dispose()


@pytest.fixture
def profiles(monkeypatch):

    timestamp = datetime(
        2026, 12, 4,
        tzinfo=timezone.utc,
    )

    resume = SimpleNamespace(
        id=10,

        cache_key="resume-version-1",

        parsed_at=timestamp,

        profile_json={
            "skills": ["Python", "SQL"],
        },

        verification_json={
            "issues": [],
        },

        verification_status="ok",

        eligible_for_matching=True,
    )

    job = SimpleNamespace(
        id=20,

        cache_key="job-version-1",

        parsed_at=timestamp,

        profile_json={
            "skill_requirements": ["Python"],
        },

        verification_json={
            "issues": [],
        },

        verification_status="ok",

        passes_verification_gate=True,
    )

    state = {
        "active_resume_id": 1,
        "resume": resume,
        "job": job,
        "calls": [],
    }

    monkeypatch.setattr(
        service,
        "get_active_resume_id",
        lambda db: state["active_resume_id"],
    )

    monkeypatch.setattr(
        service,
        "get_current_resume_profile",
        lambda db, resume_id: state["resume"],
    )

    monkeypatch.setattr(
        service,
        "get_current_job_profile",
        lambda db, job_id: state["job"],
    )

    def fake_calculate(
        snapshot,
        client,
        required_weight,
    ):

        state["calls"].append(
            snapshot
        )

        return {
            "compatibility": {
                "score": 100.0,
            },
            "qualifications": {},
            "skill_gaps": {},
        }

    monkeypatch.setattr(
        service,
        "calculate_matching_report",
        fake_calculate,
    )

    return state


def run_match(db, **kwargs):

    return service.match_job(
        db=db,
        job_id=101,
        client=FakeEmbeddingClient(),
        **kwargs,
    )


def test_cache_hit_avoids_recalculation(
    db,
    profiles,
):

    first = run_match(db)

    second = run_match(db)

    assert first["cache_hit"] is False

    assert second["cache_hit"] is True

    assert first["id"] == second["id"]

    assert first["report"] == second["report"]

    assert len(profiles["calls"]) == 1

    assert not second["automatic_matching_allowed"]


def test_job_profile_change_invalidates_cache(
    db,
    profiles,
):

    first = run_match(db)

    profiles["job"].cache_key = (
        "job-version-2"
    )

    second = run_match(db)

    assert second["cache_hit"] is False

    assert (
        first["cache_key"]
        != second["cache_key"]
    )

    assert len(profiles["calls"]) == 2


def test_resume_profile_change_invalidates_cache(
    db,
    profiles,
):

    first = run_match(db)

    profiles["resume"].profile_json = {
        "skills": ["Python", "SQL", "Docker"],
    }

    second = run_match(db)

    assert second["cache_hit"] is False

    assert first["id"] != second["id"]


def test_active_resume_change_invalidates_cache(
    db,
    profiles,
):

    first = run_match(db)

    profiles["active_resume_id"] = 2

    second = run_match(db)

    assert first["resume_id"] == 1

    assert second["resume_id"] == 2

    assert second["cache_hit"] is False


def test_scoring_weight_change_invalidates_cache(
    db,
    profiles,
):

    first = run_match(
        db,
        required_weight=0.8,
    )

    second = run_match(
        db,
        required_weight=0.7,
    )

    assert (
        first["cache_key"]
        != second["cache_key"]
    )

    assert len(profiles["calls"]) == 2


@pytest.mark.parametrize(
    "profile_type,error_code",
    [
        (
            "resume",
            "resume_not_verified",
        ),
        (
            "job",
            "job_not_verified",
        ),
    ],
)
def test_unverified_profile_blocks_matching(
    db,
    profiles,
    profile_type,
    error_code,
):

    profiles[profile_type].verification_status = (
        "review_required"
    )

    with pytest.raises(
        service.MatchingStateError
    ) as exc:

        run_match(db)

    assert exc.value.code == error_code

    assert profiles["calls"] == []


def test_no_active_resume_blocks_matching(
    db,
    profiles,
):

    profiles["active_resume_id"] = None

    with pytest.raises(
        service.MatchingStateError
    ) as exc:

        run_match(db)

    assert exc.value.code == (
        "no_active_resume"
    )


def test_profile_change_during_analysis(
    db,
    profiles,
    monkeypatch,
):

    def changed_during_analysis(**kwargs):

        profiles["job"].cache_key = (
            "changed-during-matching"
        )

        return {
            "compatibility": {
                "score": 100,
            },
        }

    monkeypatch.setattr(
        service,
        "calculate_matching_report",
        changed_during_analysis,
    )

    with pytest.raises(
        service.MatchingStateError
    ) as exc:

        run_match(db)

    assert exc.value.code == (
        "profiles_changed"
    )

    records = db.execute(
        select(ProfileMatch)
    ).scalars().all()

    assert records == []


def test_failed_analysis_is_not_cached(
    db,
    profiles,
    monkeypatch,
):

    def failed_analysis(**kwargs):

        raise RuntimeError(
            "Embedding generation failed."
        )

    monkeypatch.setattr(
        service,
        "calculate_matching_report",
        failed_analysis,
    )

    with pytest.raises(RuntimeError):

        run_match(db)

    records = db.execute(
        select(ProfileMatch)
    ).scalars().all()

    assert records == []


def test_model_revision_invalidates_cache(
    db,
    profiles,
    monkeypatch,
):

    first = run_match(db)

    monkeypatch.setattr(
        service,
        "EMBEDDING_MODEL_REVISION",
        "2",
    )

    second = run_match(db)

    assert second["cache_hit"] is False

    assert (
        first["cache_key"]
        != second["cache_key"]
    )

def test_provisional_matching_requires_snapshot(
    db,
    profiles,
    monkeypatch,
):

    profiles["job"].verification_status = (
        "review_required"
    )

    monkeypatch.setattr(
        service,
        "authorize_reviewed_profile",
        lambda **kwargs: {
            "profile_type": "job",
            "source_id": 101,
            "review_id": 1,
            "verification_status": "review_required",
            "issue_codes": [
                "qualification_sections_not_identified"
            ],
        },
    )

    with pytest.raises(
        service.MatchingStateError
    ) as exc:

        run_match(
            db,
            allow_provisional=True,
        )

    assert exc.value.code == (
        "provisional_snapshot_required"
    )

    assert profiles["calls"] == []


def test_provisional_matching_cache_reuse(
    db,
    profiles,
    monkeypatch,
):

    profiles["job"].verification_status = (
        "review_required"
    )

    monkeypatch.setattr(
        service,
        "EmbeddingClient",
        FakeEmbeddingClient,
    )

    monkeypatch.setattr(
        service,
        "authorize_reviewed_profile",
        lambda **kwargs: {
            "profile_type": "job",
            "source_id": 101,
            "review_id": 1,
            "verification_status": "review_required",
            "issue_codes": [
                "qualification_sections_not_identified"
            ],
        },
    )

    status = service.get_matching_status(
        db,
        101,
    )

    assert status["allowed"] is True

    assert status["analysis_mode"] == "provisional"

    assert status["requires_provisional_consent"]

    first = run_match(
        db,
        allow_provisional=True,
        expected_cache_key=status["expected_cache_key"],
    )

    second = run_match(
        db,
        allow_provisional=True,
        expected_cache_key=status["expected_cache_key"],
    )

    assert first["cache_hit"] is False

    assert second["cache_hit"] is True

    assert first["id"] == second["id"]

    assert len(profiles["calls"]) == 1