from unittest.mock import Mock

import pytest

from app.services import matching_readiness as service

from app.services.profile_readiness import (
    ProfileReadiness,
)


@pytest.mark.parametrize(
    "resume_status, job_status, expected_blockers",
    [
        ("verified", "verified", ()),

        (None, "verified", (
            "no_active_resume",
        )),

        ("missing", "verified", (
            "resume_missing",
        )),

        ("verified", "missing", (
            "job_missing",
        )),

        ("stale", "verified", (
            "resume_stale",
        )),

        ("verified", "stale", (
            "job_stale",
        )),

        ("review_required", "verified", (
            "resume_review_required",
        )),

        ("verified", "review_required", (
            "job_review_required",
        )),

        ("blocked", "blocked", (
            "resume_blocked",
            "job_blocked",
        )),

        (None, "stale", (
            "no_active_resume",
            "job_stale",
        )),
    ],
)
def test_matching_readiness(
    monkeypatch,
    resume_status,
    job_status,
    expected_blockers,
):

    resume = (
        ProfileReadiness(
            profile_type="resume",
            source_id=2,
            status=resume_status,
        )
        if resume_status is not None
        else None
    )

    job = ProfileReadiness(
        profile_type="job",
        source_id=5,
        status=job_status,
    )

    resume_loader = Mock(
        return_value=resume,
    )

    job_loader = Mock(
        return_value=job,
    )

    monkeypatch.setattr(
        service,
        "get_active_resume_readiness",
        resume_loader,
    )

    monkeypatch.setattr(
        service,
        "get_job_readiness",
        job_loader,
    )

    db = Mock()

    result = service.get_matching_readiness(
        db,
        5,
    )

    assert result.job_id == 5

    assert result.active_resume_id == (
        2 if resume is not None else None
    )

    assert result.resume_readiness == resume

    assert result.job_readiness == job

    assert result.blockers == expected_blockers

    assert result.profiles_ready == (
        not expected_blockers
    )

    assert not result.automatic_matching_allowed

    resume_loader.assert_called_once_with(db)

    job_loader.assert_called_once_with(db, 5)