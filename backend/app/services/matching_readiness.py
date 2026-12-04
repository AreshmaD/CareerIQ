from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.services.active_resume import (
    get_active_resume_readiness,
)
from app.services.profile_readiness import (
    ProfileReadiness,
    get_job_readiness,
)


MATCHING_READINESS_VERSION = "1.0"


@dataclass(frozen=True)
class MatchingReadiness:

    job_id: int

    active_resume_id: int | None

    resume_readiness: ProfileReadiness | None

    job_readiness: ProfileReadiness

    blockers: tuple[str, ...]

    @property
    def profiles_ready(self) -> bool:
        return not self.blockers

    @property
    def automatic_matching_allowed(self) -> bool:
        # Matching authorization belongs to Phase 4.
        return False


def get_matching_readiness(
    db: Session,
    job_id: int,
) -> MatchingReadiness:

    resume = get_active_resume_readiness(db)

    job = get_job_readiness(db, job_id)

    blockers = []

    if resume is None:

        blockers.append("no_active_resume")

    elif not resume.is_verified:

        blockers.append(
            f"resume_{resume.status}"
        )

    if not job.is_verified:

        blockers.append(
            f"job_{job.status}"
        )

    return MatchingReadiness(
        job_id=job_id,

        active_resume_id=(
            resume.source_id
            if resume is not None
            else None
        ),

        resume_readiness=resume,

        job_readiness=job,

        blockers=tuple(blockers),
    )