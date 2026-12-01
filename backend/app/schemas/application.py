from datetime import datetime

from pydantic import BaseModel, ConfigDict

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