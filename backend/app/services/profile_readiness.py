from dataclasses import dataclass
from typing import Literal

from sqlalchemy.orm import Session

from app.services.resume_profile import (
    ProfileStateError,
    get_current_resume_profile,
)

from app.services.job_profile import (
    JobProfileStateError,
    get_current_job_profile,
)


ProfileKind = Literal["resume", "job"]

ReadinessStatus = Literal[
    "missing",
    "stale",
    "review_required",
    "verified",
    "blocked",
]


PROFILE_READINESS_VERSION = "1.0"


@dataclass(frozen=True)
class ProfileReadiness:

    profile_type: ProfileKind

    source_id: int

    status: ReadinessStatus

    profile_id: int | None = None

    reason: str | None = None

    automatic_matching_allowed: bool = False

    @property
    def is_verified(self) -> bool:

        return self.status == "verified"

    @property
    def requires_review(self) -> bool:

        return self.status == "review_required"


# ==================================================
# 1. NORMALIZE PROFILE STATE ERRORS
# ==================================================


def resolve_state_error(
    profile_type: ProfileKind,
    source_id: int,
    code: str,
) -> ProfileReadiness:

    missing_codes = {
        "profile_not_found",
        "resume_not_found",
        "job_not_found",
        "extraction_not_found",
        "extraction_required",
        "resume_extraction_required",
        "job_description_required",
    }

    stale_codes = {
        "stale_profile",
        "stale_extraction",
        "source_changed",
    }

    if code in missing_codes:

        status = "missing"

    elif code in stale_codes:

        status = "stale"

    else:

        # Unknown profile-state restrictions
        # must never be treated as verified.

        status = "blocked"

    return ProfileReadiness(
        profile_type=profile_type,
        source_id=source_id,
        status=status,
        reason=code,
    )


# ==================================================
# 2. RESOLVE VERIFICATION STATUS
# ==================================================


def resolve_verification(
    profile_type: ProfileKind,
    source_id: int,
    profile_id: int,
    verification_status: str,
    verification_passed: bool,
) -> ProfileReadiness:

    if verification_status == "review_required":

        status = "review_required"

        reason = "verification_requires_review"

    elif verification_status != "ok":

        status = "blocked"

        reason = "unknown_verification_status"

    elif not verification_passed:

        status = "blocked"

        reason = "verification_gate_failed"

    else:

        status = "verified"

        reason = None

    return ProfileReadiness(
        profile_type=profile_type,
        source_id=source_id,
        profile_id=profile_id,
        status=status,
        reason=reason,

        # Matching authorization belongs to Phase 4.
        automatic_matching_allowed=False,
    )


# ==================================================
# 3. RESUME PROFILE READINESS
# ==================================================


def get_resume_readiness(
    db: Session,
    resume_id: int,
) -> ProfileReadiness:

    try:

        record = get_current_resume_profile(
            db,
            resume_id,
        )

    except ProfileStateError as error:

        return resolve_state_error(
            profile_type="resume",
            source_id=resume_id,
            code=error.code,
        )

    return resolve_verification(
        profile_type="resume",
        source_id=resume_id,
        profile_id=record.id,
        verification_status=(
            record.verification_status
        ),
        verification_passed=(
            record.eligible_for_matching
        ),
    )


# ==================================================
# 4. JOB PROFILE READINESS
# ==================================================


def get_job_readiness(
    db: Session,
    job_id: int,
) -> ProfileReadiness:

    try:

        record = get_current_job_profile(
            db,
            job_id,
        )

    except JobProfileStateError as error:

        return resolve_state_error(
            profile_type="job",
            source_id=job_id,
            code=error.code,
        )

    return resolve_verification(
        profile_type="job",
        source_id=job_id,
        profile_id=record.id,
        verification_status=(
            record.verification_status
        ),
        verification_passed=(
            record.passes_verification_gate
        ),
    )