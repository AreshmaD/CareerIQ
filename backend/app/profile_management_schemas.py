from pydantic import BaseModel, ConfigDict, Field

from app.services.profile_readiness import (
    ProfileKind,
    ReadinessStatus,
)


class ActiveResumeUpdate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    resume_id: int = Field(
        gt=0,
        strict=True,
    )


class ActiveResumeResponse(BaseModel):

    resume_id: int | None


class ProfileReadinessResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True,
    )

    profile_type: ProfileKind

    source_id: int

    profile_id: int | None = None

    status: ReadinessStatus

    reason: str | None = None

    is_verified: bool

    requires_review: bool

    automatic_matching_allowed: bool

class MatchingReadinessResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True,
    )

    job_id: int

    active_resume_id: int | None

    resume_readiness: ProfileReadinessResponse | None

    job_readiness: ProfileReadinessResponse

    blockers: list[str]

    profiles_ready: bool

    automatic_matching_allowed: bool