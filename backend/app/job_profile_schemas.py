from datetime import datetime, timezone
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)


VerificationStatus = Literal[
    "ok",
    "review_required",
]


class VerificationNoticeRead(BaseModel):

    path: str
    code: str
    message: str


class JobVerificationReportRead(BaseModel):

    pipeline_version: str

    document_quality: VerificationStatus
    document_quality_warnings: list[str]

    section_count: int

    checked_items: int
    retained_items: int
    excluded_items: int
    retention_rate: float

    qualification_count: int

    status: VerificationStatus

    passes_verification_gate: bool
    matching_enabled: bool
    eligible_for_matching: bool

    repair_count: int

    repairs: list[VerificationNoticeRead]
    issues: list[VerificationNoticeRead]


class JobProfileResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: int

    job_id: int

    source_hash: str

    cache_key: str

    model_name: str

    pipeline_versions: dict[str, str]

    profile: JobDescriptionProfile = Field(
        validation_alias="profile_json",
    )

    verification: JobVerificationReportRead = Field(
        validation_alias="verification_json",
    )

    verification_status: VerificationStatus

    passes_verification_gate: bool

    eligible_for_matching: bool

    parsed_at: datetime

    @field_validator("parsed_at")
    @classmethod
    def normalize_timestamp(
        cls,
        value: datetime,
    ) -> datetime:

        # SQLite may return a naive datetime.
        # CareerIQ stores timestamps in UTC.

        if value.tzinfo is None:
            return value.replace(
                tzinfo=timezone.utc
            )

        return value.astimezone(timezone.utc)