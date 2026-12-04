from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.services import profile_readiness as service


# ==================================================
# 1. TEST HELPERS
# ==================================================


def make_record(
    status="ok",
    gate=True,
    eligible=True,
):

    return SimpleNamespace(
        id=10,
        verification_status=status,
        passes_verification_gate=gate,
        eligible_for_matching=eligible,
    )


# ==================================================
# 2. VERIFIED RESUME
# ==================================================


def test_verified_resume(monkeypatch):

    loader = Mock(
        return_value=make_record()
    )

    monkeypatch.setattr(
        service,
        "get_current_resume_profile",
        loader,
    )

    db = Mock()

    result = service.get_resume_readiness(
        db,
        1,
    )

    assert result.profile_type == "resume"

    assert result.source_id == 1

    assert result.profile_id == 10

    assert result.status == "verified"

    assert result.is_verified

    assert not result.requires_review

    assert not result.automatic_matching_allowed

    loader.assert_called_once_with(db, 1)


# ==================================================
# 3. VERIFIED JOB WITH MATCHING DISABLED
# ==================================================


def test_verified_job(monkeypatch):

    loader = Mock(
        return_value=make_record(
            gate=True,
            eligible=False,
        )
    )

    monkeypatch.setattr(
        service,
        "get_current_job_profile",
        loader,
    )

    db = Mock()

    result = service.get_job_readiness(
        db,
        5,
    )

    assert result.profile_type == "job"

    assert result.source_id == 5

    assert result.status == "verified"

    assert result.is_verified

    assert not result.automatic_matching_allowed

    loader.assert_called_once_with(db, 5)


# ==================================================
# 4. REVIEW REQUIRED
# ==================================================


@pytest.mark.parametrize(
    "profile_type",
    ["resume", "job"],
)
def test_review_required(
    monkeypatch,
    profile_type,
):

    record = make_record(
        status="review_required",
        gate=False,
        eligible=False,
    )

    monkeypatch.setattr(
        service,
        f"get_current_{profile_type}_profile",
        Mock(return_value=record),
    )

    getter = getattr(
        service,
        f"get_{profile_type}_readiness",
    )

    result = getter(Mock(), 1)

    assert result.status == "review_required"

    assert result.requires_review

    assert not result.is_verified

    assert not result.automatic_matching_allowed


# ==================================================
# 5. FAILED VERIFICATION GATE
# ==================================================


@pytest.mark.parametrize(
    "profile_type",
    ["resume", "job"],
)
def test_failed_gate_is_blocked(
    monkeypatch,
    profile_type,
):

    record = make_record(
        status="ok",
        gate=False,
        eligible=False,
    )

    monkeypatch.setattr(
        service,
        f"get_current_{profile_type}_profile",
        Mock(return_value=record),
    )

    getter = getattr(
        service,
        f"get_{profile_type}_readiness",
    )

    result = getter(Mock(), 1)

    assert result.status == "blocked"

    assert result.reason == (
        "verification_gate_failed"
    )

    assert not result.is_verified

    assert not result.automatic_matching_allowed


# ==================================================
# 6. MISSING AND STALE PROFILES
# ==================================================


@pytest.mark.parametrize(
    "profile_type, code, expected",
    [
        ("resume", "profile_not_found", "missing"),
        ("job", "profile_not_found", "missing"),
        ("resume", "stale_profile", "stale"),
        ("job", "stale_profile", "stale"),
    ],
)
def test_profile_state_errors(
    monkeypatch,
    profile_type,
    code,
    expected,
):

    error_class = (
        service.ProfileStateError

        if profile_type == "resume"

        else service.JobProfileStateError
    )

    loader = Mock(
        side_effect=error_class(
            code,
            "Test profile state error.",
        )
    )

    monkeypatch.setattr(
        service,
        f"get_current_{profile_type}_profile",
        loader,
    )

    getter = getattr(
        service,
        f"get_{profile_type}_readiness",
    )

    result = getter(Mock(), 1)

    assert result.status == expected

    assert result.reason == code

    assert result.profile_id is None

    assert not result.is_verified

    assert not result.automatic_matching_allowed


# ==================================================
# 7. UNKNOWN VERIFICATION STATUS
# ==================================================


def test_unknown_status_is_blocked(
    monkeypatch,
):

    monkeypatch.setattr(
        service,
        "get_current_job_profile",
        Mock(
            return_value=make_record(
                status="unexpected_status",
            )
        ),
    )

    result = service.get_job_readiness(
        Mock(),
        1,
    )

    assert result.status == "blocked"

    assert result.reason == (
        "unknown_verification_status"
    )

    assert not result.automatic_matching_allowed


# ==================================================
# 8. UNEXPECTED ERRORS ARE NOT HIDDEN
# ==================================================


def test_unexpected_error_is_not_hidden(
    monkeypatch,
):

    monkeypatch.setattr(
        service,
        "get_current_job_profile",
        Mock(
            side_effect=RuntimeError(
                "Unexpected database failure."
            )
        ),
    )

    with pytest.raises(RuntimeError):

        service.get_job_readiness(
            Mock(),
            1,
        )