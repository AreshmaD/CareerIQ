from datetime import datetime, timezone

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models import ApplicationStatus

from app.schemas.application import ApplicationCreate

from app.repositories import (
    application_repository,
    job_repository
)

from app.services.catalog_service import (
    DuplicateRecordError,
    RecordNotFoundError
)


class InvalidApplicationError(Exception):
    pass


def create_application(
    db: Session,
    payload: ApplicationCreate
):

    # 1. Verify the job exists
    job = job_repository.get_job_by_id(
        db, payload.job_id
    )

    if job is None:
        raise RecordNotFoundError("Job not found")

    # 2. Prevent duplicate applications
    existing = (
        application_repository.get_application_by_job_id(
            db, payload.job_id
        )
    )

    if existing:
        raise DuplicateRecordError(
            "An application already exists for this job"
        )

    # 3. Determine application date
    now = datetime.now(
        timezone.utc
    ).replace(tzinfo=None)

    applied_at = payload.applied_at or now

    if (
        job.posted_at is not None
        and applied_at < job.posted_at
    ):
        raise InvalidApplicationError(
            "Application date cannot be before job posting date"
        )

    try:

        # 4. Create application
        application = (
            application_repository.create_application(
                db,
                {
                    "job_id": payload.job_id,
                    "status": ApplicationStatus.APPLIED,
                    "priority": payload.priority,
                    "applied_at": applied_at,
                    "resume_version": payload.resume_version,
                    "notes": payload.notes,
                    "created_at": now,
                    "updated_at": now
                }
            )
        )

        # 5. Create initial history event
        application_repository.create_application_event(
            db,
            {
                "application_id": application.id,
                "old_status": None,
                "new_status": ApplicationStatus.APPLIED,
                "event_at": applied_at,
                "source": "manual",
                "notes": "Application recorded"
            }
        )

        # 6. Commit both records
        db.commit()

    except IntegrityError as exc:

        db.rollback()

        existing = (
            application_repository.get_application_by_job_id(
                db, payload.job_id
            )
        )

        if existing:
            raise DuplicateRecordError(
                "An application already exists for this job"
            ) from exc

        raise

    except Exception:

        db.rollback()
        raise

    db.refresh(application)

    return application