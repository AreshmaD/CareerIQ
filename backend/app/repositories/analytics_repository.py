from sqlalchemy import select, func, case
from sqlalchemy.orm import Session

from app.models import (
    Company,
    Job,
    Application,
    ApplicationEvent,
    ApplicationStatus
)


S = ApplicationStatus


ACTIVE_STATUSES = (
    S.APPLIED,
    S.SCREENING,
    S.ASSESSMENT,
    S.INTERVIEW,
    S.OFFER
)


RESPONSE_STATUSES = (
    S.SCREENING,
    S.ASSESSMENT,
    S.INTERVIEW,
    S.OFFER,
    S.ACCEPTED,
    S.DECLINED,
    S.REJECTED
)


OFFER_STATUSES = (
    S.OFFER,
    S.ACCEPTED,
    S.DECLINED
)


def get_catalog_metrics(db: Session):

    total_companies = db.scalar(
        select(func.count(Company.id))
    )

    total_jobs = db.scalar(
        select(func.count(Job.id))
    )

    active_jobs = db.scalar(
        select(func.count(Job.id)).where(
            Job.is_active.is_(True)
        )
    )

    return {
        "total_companies": total_companies,
        "total_jobs": total_jobs,
        "active_jobs": active_jobs
    }

def get_application_metrics(db: Session):

    # Aggregate history into one row per application.
    history = (
        select(
            ApplicationEvent.application_id,

            func.max(
                case(
                    (
                        ApplicationEvent.new_status
                        == S.INTERVIEW,
                        1
                    ),
                    else_=0
                )
            ).label("reached_interview"),

            func.max(
                case(
                    (
                        ApplicationEvent.new_status.in_(
                            OFFER_STATUSES
                        ),
                        1
                    ),
                    else_=0
                )
            ).label("received_offer"),

            func.max(
                case(
                    (
                        ApplicationEvent.new_status
                        == S.ACCEPTED,
                        1
                    ),
                    else_=0
                )
            ).label("accepted_offer"),

            func.min(
                case(
                    (
                        ApplicationEvent.new_status.in_(
                            RESPONSE_STATUSES
                        ),
                        ApplicationEvent.event_at
                    ),
                    else_=None
                )
            ).label("first_response_at")
        )
        .join(
            Application,
            Application.id
            == ApplicationEvent.application_id
        )
        .where(
            ApplicationEvent.event_at
            >= Application.applied_at
        )
        .group_by(
            ApplicationEvent.application_id
        )
        .subquery()
    )

    # Aggregate application-level metrics.
    stmt = (
        select(
            func.count(
                Application.id
            ).label("total_applications"),

            func.count(
                case(
                    (
                        Application.status.in_(
                            ACTIVE_STATUSES
                        ),
                        1
                    )
                )
            ).label("active_applications"),

            func.count(
                history.c.first_response_at
            ).label("responded_applications"),

            func.coalesce(
                func.sum(
                    history.c.reached_interview
                ),
                0
            ).label("interviewed_applications"),

            func.coalesce(
                func.sum(
                    history.c.received_offer
                ),
                0
            ).label("offered_applications"),

            func.coalesce(
                func.sum(
                    history.c.accepted_offer
                ),
                0
            ).label("accepted_applications"),

            func.avg(
                func.julianday(
                    history.c.first_response_at
                )
                -
                func.julianday(
                    Application.applied_at
                )
            ).label("average_response_days")
        )
        .select_from(Application)
        .outerjoin(
            history,
            history.c.application_id
            == Application.id
        )
    )

    result = db.execute(stmt).mappings().one()

    return dict(result)

def get_pipeline_counts(db: Session):

    stmt = (
        select(
            Application.status,
            func.count(Application.id).label("count")
        )
        .group_by(Application.status)
    )

    rows = db.execute(stmt).all()

    return {
        status: count
        for status, count in rows
    }