from sqlalchemy import select, func, case, and_, literal
from typing import Literal
from sqlalchemy.orm import Session
from datetime import date, datetime, time
from app.models import FollowUp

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

def get_daily_application_counts(
    db: Session,
    start_date: date,
    end_date_exclusive: date
):

    start_at = datetime.combine(
        start_date, time.min
    )

    end_at = datetime.combine(
        end_date_exclusive, time.min
    )

    application_date = func.date(
        Application.applied_at
    )

    stmt = (
        select(
            application_date.label("day"),

            func.count(
                Application.id
            ).label("count")
        )
        .where(
            Application.applied_at >= start_at,
            Application.applied_at < end_at
        )
        .group_by(application_date)
        .order_by(application_date)
    )

    rows = db.execute(stmt).all()

    return {
        date.fromisoformat(day): count
        for day, count in rows
    }

def count_distinct_applications(condition):

    return func.count(
        func.distinct(
            case(
                (
                    condition,
                    Application.id
                ),
                else_=None
            )
        )
    )

def get_grouped_performance(
    db: Session,
    group_by: Literal["category", "company", "resume"]
):

    # 1. Determine the grouping dimension.
    if group_by == "category":

        group_name = func.coalesce(
            func.nullif(
                func.trim(Job.category),
                ""
            ),
            "Uncategorized"
        )

        group_id = literal(None)

        grouping_columns = [
            group_name
        ]

    elif group_by == "company":

        group_name = Company.name

        group_id = Company.id

        grouping_columns = [
            Company.id,
            Company.name
        ]

    elif group_by == "resume":

        group_name = func.coalesce(
            func.nullif(
                func.trim(Application.resume_version),
                ""
            ),
            "Not specified"
        )

        group_id = literal(None)
        grouping_columns = [group_name]


    else:

        raise ValueError(
            "Unsupported grouping dimension"
        )

    # 2. Count unique applications.
    total = func.count(
        func.distinct(Application.id)
    )

    # 3. Build the aggregation query.
    stmt = (
        select(

            group_name.label("name"),

            group_id.label("company_id"),

            total.label("total_applications"),

            count_distinct_applications(
                Application.status.in_(
                    ACTIVE_STATUSES
                )
            ).label("active_applications"),

            count_distinct_applications(
                ApplicationEvent.new_status.in_(
                    RESPONSE_STATUSES
                )
            ).label("responded_applications"),

            count_distinct_applications(
                ApplicationEvent.new_status
                == S.INTERVIEW
            ).label("interviewed_applications"),

            count_distinct_applications(
                ApplicationEvent.new_status.in_(
                    OFFER_STATUSES
                )
            ).label("offered_applications"),

            count_distinct_applications(
                ApplicationEvent.new_status
                == S.ACCEPTED
            ).label("accepted_applications")
        )
        .select_from(Application)
        .join(
            Job,
            Job.id == Application.job_id
        )
    )

    # 4. Join companies when needed.
    if group_by == "company":

        stmt = stmt.join(
            Company,
            Company.id == Job.company_id
        )

    # 5. Include historical application events.
    stmt = stmt.outerjoin(

        ApplicationEvent,

        and_(
            ApplicationEvent.application_id
            == Application.id,

            ApplicationEvent.event_at
            >= Application.applied_at
        )
    )

    # 6. Group and sort the results.
    stmt = (
        stmt
        .group_by(*grouping_columns)
        .order_by(
            total.desc(),
            group_name.asc()
        )
    )

    rows = db.execute(
        stmt
    ).mappings().all()

    return [
        dict(row)
        for row in rows
    ]

def get_follow_up_workload(
    db: Session,
    start_at: datetime,
    end_at: datetime
):

    pending = FollowUp.completed.is_(False)

    stmt = select(

        func.count(
            FollowUp.id
        ).label("total_follow_ups"),

        func.count(
            case((pending, 1))
        ).label("pending"),

        func.count(
            case(
                (FollowUp.completed.is_(True), 1)
            )
        ).label("completed"),

        func.count(
            case(
                (
                    and_(
                        pending,
                        FollowUp.due_at < start_at
                    ),
                    1
                )
            )
        ).label("overdue"),

        func.count(
            case(
                (
                    and_(
                        pending,
                        FollowUp.due_at >= start_at,
                        FollowUp.due_at < end_at
                    ),
                    1
                )
            )
        ).label("due_today"),

        func.count(
            case(
                (
                    and_(
                        pending,
                        FollowUp.due_at >= end_at
                    ),
                    1
                )
            )
        ).label("upcoming")
    )

    result = db.execute(
        stmt
    ).mappings().one()

    return dict(result)

def get_pending_follow_up_actions(
    db: Session,
    limit: int = 10
):

    stmt = (
        select(
            FollowUp.id,
            FollowUp.application_id,
            FollowUp.task,
            FollowUp.due_at,
            FollowUp.notes,

            Job.title.label("job_title"),

            Company.name.label("company_name")
        )
        .select_from(FollowUp)
        .join(
            Application,
            Application.id
            == FollowUp.application_id
        )
        .join(
            Job,
            Job.id == Application.job_id
        )
        .join(
            Company,
            Company.id == Job.company_id
        )
        .where(
            FollowUp.completed.is_(False)
        )
        .order_by(
            FollowUp.due_at.asc(),
            FollowUp.id.asc()
        )
        .limit(limit)
    )

    rows = db.execute(
        stmt
    ).mappings().all()

    return [
        dict(row)
        for row in rows
    ]

