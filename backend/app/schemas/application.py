from datetime import datetime, timezone

from pydantic import (BaseModel, ConfigDict, Field, field_validator, model_validator)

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

class ApplicationUpdate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    status: ApplicationStatus | None = None

    priority: Priority | None = None

    resume_version: str | None = Field(
        default=None,
        max_length=100
    )

    notes: str | None = Field(
        default=None,
        max_length=10000
    )

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError(
                "At least one field must be provided"
            )

        for field in ("status", "priority"):

            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):
                raise ValueError(
                    f"{field} cannot be null"
                )

        return self