from datetime import datetime, timezone

from pydantic import (BaseModel, ConfigDict, Field, field_validator)

from app.models import ApplicationStatus, Priority
from app.schemas.job import JobResponse


class ApplicationResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int

    status: ApplicationStatus
    priority: Priority

    applied_at: datetime

    resume_version: str | None = None
    notes: str | None = None

    created_at: datetime
    updated_at: datetime

    job: JobResponse


class ApplicationEventResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int

    old_status: ApplicationStatus | None = None
    new_status: ApplicationStatus

    event_at: datetime
    notes: str | None = None
    source: str | None = None

class ApplicationCreate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    job_id: int = Field(gt=0)

    priority: Priority = Priority.MEDIUM

    applied_at: datetime | None = None

    resume_version: str | None = Field(
        default=None,
        max_length=100
    )

    notes: str | None = Field(
        default=None,
        max_length=10000
    )

    @field_validator("applied_at")
    @classmethod
    def validate_applied_at(cls, value):

        if value is None:
            return value

        if value.tzinfo is not None:
            value = value.astimezone(
                timezone.utc
            ).replace(tzinfo=None)

        now = datetime.now(
            timezone.utc
        ).replace(tzinfo=None)

        if value > now:
            raise ValueError(
                "Application date cannot be in the future"
            )

        return value