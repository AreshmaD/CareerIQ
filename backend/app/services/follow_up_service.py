from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.schemas.follow_up import (
    FollowUpCreate,
    FollowUpUpdate
)

from app.repositories import (
    follow_up_repository,
    application_repository
)

from app.services.catalog_service import (
    RecordNotFoundError
)


def utc_now():

    return datetime.now(
        timezone.utc
    ).replace(tzinfo=None)


def create_follow_up(
    db: Session,
    payload: FollowUpCreate
):

    application = (
        application_repository.get_application_by_id(
            db,
            payload.application_id
        )
    )

    if application is None:

        raise RecordNotFoundError(
            "Application not found"
        )

    data = payload.model_dump()

    data["completed"] = False
    data["completed_at"] = None
    data["created_at"] = utc_now()

    try:

        follow_up = (
            follow_up_repository.create_follow_up(
                db, data
            )
        )

        db.commit()

    except Exception:

        db.rollback()
        raise

    db.refresh(follow_up)

    return follow_up


def update_follow_up(
    db: Session,
    follow_up_id: int,
    payload: FollowUpUpdate
):

    follow_up = (
        follow_up_repository.get_follow_up_by_id(
            db, follow_up_id
        )
    )

    if follow_up is None:

        raise RecordNotFoundError(
            "Follow-up not found"
        )

    changes = payload.model_dump(
        exclude_unset=True
    )

    # Manage completion timestamps automatically.
    if "completed" in changes:

        new_completed = changes["completed"]

        if new_completed and not follow_up.completed:

            changes["completed_at"] = utc_now()

        elif not new_completed and follow_up.completed:

            changes["completed_at"] = None

    # Remove unchanged fields.
    changes = {
        field: value
        for field, value in changes.items()
        if getattr(follow_up, field) != value
    }

    if not changes:

        return follow_up

    try:

        follow_up_repository.update_follow_up(
            db,
            follow_up,
            changes
        )

        db.commit()

    except Exception:

        db.rollback()
        raise

    db.refresh(follow_up)

    return follow_up