from sqlalchemy import select, update 
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Application,
    ApplicationEvent,
    ApplicationStatus,
    Priority,
    Job
)


def get_applications(
    db: Session,
    status: ApplicationStatus | None = None,
    priority: Priority | None = None,
    skip: int = 0,
    limit: int = 100
):

    stmt = select(Application).options(
        selectinload(Application.job)
        .selectinload(Job.company)
    )

    if status is not None:
        stmt = stmt.where(
            Application.status == status
        )

    if priority is not None:
        stmt = stmt.where(
            Application.priority == priority
        )

    stmt = (
        stmt
        .order_by(
            Application.applied_at.desc(),
            Application.id.desc()
        )
        .offset(skip)
        .limit(limit)
    )

    return db.scalars(stmt).all()


def get_application_by_id(
    db: Session,
    application_id: int
):

    stmt = (
        select(Application)
        .options(
            selectinload(Application.job)
            .selectinload(Job.company)
        )
        .where(Application.id == application_id)
    )

    return db.scalar(stmt)


def get_application_events(
    db: Session,
    application_id: int
):

    stmt = (
        select(ApplicationEvent)
        .where(
            ApplicationEvent.application_id
            == application_id
        )
        .order_by(
            ApplicationEvent.event_at,
            ApplicationEvent.id
        )
    )

    return db.scalars(stmt).all()

def get_application_by_job_id(
    db: Session,
    job_id: int
):

    stmt = select(Application).where(
        Application.job_id == job_id
    )

    return db.scalar(stmt)


def create_application(
    db: Session,
    data: dict
):

    application = Application(**data)

    db.add(application)
    db.flush()

    return application


def create_application_event(
    db: Session,
    data: dict
):

    event = ApplicationEvent(**data)

    db.add(event)
    db.flush()

    return event

def update_application(
    db: Session,
    application: Application,
    changes: dict
):

    stmt = (
        update(Application)
        .where(
            Application.id == application.id,
            Application.updated_at
            == application.updated_at
        )
        .values(**changes)
        .execution_options(
            synchronize_session=False
        )
    )

    result = db.execute(stmt)

    return result.rowcount == 1