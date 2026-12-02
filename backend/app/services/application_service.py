from datetime import datetime, timezone

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models import ApplicationStatus

from app.schemas.application import (ApplicationCreate, ApplicationUpdate)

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

class InvalidStatusTransitionError(Exception):
    pass


class ConcurrentApplicationUpdateError(Exception):
    pass


S = ApplicationStatus


ALLOWED_TRANSITIONS = {

    S.APPLIED: {
        S.SCREENING,
        S.ASSESSMENT,
        S.INTERVIEW,
        S.OFFER,
        S.REJECTED,
        S.WITHDRAWN,
        S.CLOSED
    },

    S.SCREENING: {
        S.ASSESSMENT,
        S.INTERVIEW,
        S.OFFER,
        S.REJECTED,
        S.WITHDRAWN,
        S.CLOSED
    },

    S.ASSESSMENT: {
        S.INTERVIEW,
        S.OFFER,
        S.REJECTED,
        S.WITHDRAWN,
        S.CLOSED
    },

    S.INTERVIEW: {
        S.ASSESSMENT,
        S.OFFER,
        S.REJECTED,
        S.WITHDRAWN,
        S.CLOSED
    },

    S.OFFER: {
        S.ACCEPTED,
        S.DECLINED,
        S.WITHDRAWN,
        S.CLOSED
    },

    S.ACCEPTED: set(),
    S.DECLINED: set(),
    S.REJECTED: set(),
    S.WITHDRAWN: set(),
    S.CLOSED: set()
}

def validate_status_transition(
    current_status: ApplicationStatus,
    new_status: ApplicationStatus
):

    if current_status == new_status:
        return

    allowed = ALLOWED_TRANSITIONS.get(
        current_status, set()
    )

    if new_status not in allowed:

        raise InvalidStatusTransitionError(
            f"Cannot change status from "
            f"{current_status.value} "
            f"to {new_status.value}"
        )


def update_application(
    db: Session,
    application_id: int,
    payload: ApplicationUpdate
):

    application = (
        application_repository.get_application_by_id(
            db, application_id
        )
    )

    if application is None:
        raise RecordNotFoundError(
            "Application not found"
        )

    changes = payload.model_dump(
        exclude_unset=True
    )

    old_status = application.status

    new_status = changes.get(
        "status", old_status
    )

    validate_status_transition(
        old_status,
        new_status
    )

    # Remove fields that have not changed.
    changes = {
        field: value
        for field, value in changes.items()
        if getattr(application, field) != value
    }

    # Avoid unnecessary updates and history events.
    if not changes:
        return application

    now = datetime.now(
        timezone.utc
    ).replace(tzinfo=None)

    changes["updated_at"] = now

    try:

        updated = (
            application_repository.update_application(
                db,
                application,
                changes
            )
        )

        if not updated:

            raise ConcurrentApplicationUpdateError(
                "Application has changed. "
                "Refresh and try again."
            )

        # Record history only when status changes.
        if old_status != new_status:

            application_repository.create_application_event(
                db,
                {
                    "application_id": application.id,
                    "old_status": old_status,
                    "new_status": new_status,
                    "event_at": now,
                    "source": "manual",
                    "notes": (
                        f"Status changed from "
                        f"{old_status.value} "
                        f"to {new_status.value}"
                    )
                }
            )

        db.commit()

    except Exception:

        db.rollback()
        raise

    db.refresh(application)

    return application