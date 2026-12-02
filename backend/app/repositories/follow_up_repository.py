from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import FollowUp


def get_follow_ups(
    db: Session,
    application_id: int | None = None,
    completed: bool | None = None,
    skip: int = 0,
    limit: int = 100
):

    stmt = select(FollowUp)

    if application_id is not None:

        stmt = stmt.where(
            FollowUp.application_id
            == application_id
        )

    if completed is not None:

        stmt = stmt.where(
            FollowUp.completed == completed
        )

    stmt = (
        stmt
        .order_by(
            FollowUp.completed.asc(),
            FollowUp.due_at.asc(),
            FollowUp.id.asc()
        )
        .offset(skip)
        .limit(limit)
    )

    return db.scalars(stmt).all()


def get_follow_up_by_id(
    db: Session,
    follow_up_id: int
):

    return db.get(FollowUp, follow_up_id)


def create_follow_up(
    db: Session,
    data: dict
):

    follow_up = FollowUp(**data)

    db.add(follow_up)
    db.flush()

    return follow_up


def update_follow_up(
    db: Session,
    follow_up: FollowUp,
    changes: dict
):

    for field, value in changes.items():

        setattr(follow_up, field, value)

    db.flush()

    return follow_up