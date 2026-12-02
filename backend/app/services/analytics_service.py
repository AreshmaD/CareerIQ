from datetime import date, datetime, timedelta, timezone, time
from zoneinfo import ZoneInfo
from typing import Literal
from sqlalchemy.orm import Session

from app.repositories import analytics_repository

from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    PipelineStageResponse,
    PipelineResponse,
    ConversionStageResponse,
    ConversionResponse,
    TrendPointResponse,
    TrendsResponse,
    PerformanceGroupResponse,
    PerformanceResponse,
    FollowUpActionResponse,
    FollowUpWorkloadResponse
)
from app.models import ApplicationStatus

def calculate_percentage(
    numerator: int,
    denominator: int
) -> float:

    if denominator == 0:
        return 0.0

    return round(
        numerator / denominator * 100,
        2
    )


def get_overview(
    db: Session
) -> AnalyticsOverviewResponse:

    catalog = (
        analytics_repository.get_catalog_metrics(db)
    )

    applications = (
        analytics_repository.get_application_metrics(db)
    )

    total_jobs = catalog["total_jobs"]

    total_applications = (
        applications["total_applications"]
    )

    active_applications = (
        applications["active_applications"]
    )

    average_response_days = (
        applications["average_response_days"]
    )

    return AnalyticsOverviewResponse(

        total_companies=catalog["total_companies"],

        total_jobs=total_jobs,

        active_jobs=catalog["active_jobs"],

        total_applications=total_applications,

        active_applications=active_applications,

        closed_applications=(
            total_applications - active_applications
        ),

        responded_applications=(
            applications["responded_applications"]
        ),

        interviewed_applications=(
            applications["interviewed_applications"]
        ),

        offered_applications=(
            applications["offered_applications"]
        ),

        application_rate=calculate_percentage(
            total_applications,
            total_jobs
        ),

        response_rate=calculate_percentage(
            applications["responded_applications"],
            total_applications
        ),

        interview_rate=calculate_percentage(
            applications["interviewed_applications"],
            total_applications
        ),

        offer_rate=calculate_percentage(
            applications["offered_applications"],
            total_applications
        ),

        average_response_days=(
            round(average_response_days, 2)
            if average_response_days is not None
            else None
        )
    )

def get_pipeline(
    db: Session
) -> PipelineResponse:

    counts = (
        analytics_repository.get_pipeline_counts(db)
    )

    total_applications = sum(counts.values())

    stages = [

        PipelineStageResponse(

            status=status,

            count=counts.get(status, 0),

            percentage=calculate_percentage(
                counts.get(status, 0),
                total_applications
            )
        )

        for status in ApplicationStatus
    ]

    return PipelineResponse(

        total_applications=total_applications,

        stages=stages
    )

def get_conversions(
    db: Session
) -> ConversionResponse:

    metrics = (
        analytics_repository.get_application_metrics(db)
    )

    total = metrics["total_applications"]

    stage_data = [

        (
            "applied",
            "Applications submitted",
            total
        ),

        (
            "responded",
            "Employer responses",
            metrics["responded_applications"]
        ),

        (
            "interview",
            "Reached interview",
            metrics["interviewed_applications"]
        ),

        (
            "offer",
            "Received offer",
            metrics["offered_applications"]
        ),

        (
            "accepted",
            "Accepted offer",
            metrics["accepted_applications"]
        )
    ]

    stages = [

        ConversionStageResponse(

            stage=stage,

            label=label,

            count=count,

            conversion_rate=calculate_percentage(
                count,
                total
            )
        )

        for stage, label, count in stage_data
    ]

    return ConversionResponse(

        total_applications=total,

        stages=stages
    )

def get_week_start(day: date) -> date:

    return day - timedelta(
        days=day.weekday()
    )


def get_month_start(day: date) -> date:

    return day.replace(day=1)


def shift_month(
    day: date,
    months: int
) -> date:

    month_index = (
        day.year * 12
        + day.month - 1
        + months
    )

    year, month = divmod(
        month_index, 12
    )

    return date(
        year,
        month + 1,
        1
    )

def get_trends(
    db: Session,
    interval: Literal["weekly", "monthly"] = "weekly",
    periods: int = 12,
    as_of: date | None = None
) -> TrendsResponse:

    reference_date = (
        as_of
        or datetime.now(timezone.utc).date()
    )

    # 1. Generate calendar period boundaries.
    if interval == "weekly":

        current_start = get_week_start(
            reference_date
        )

        period_starts = [
            current_start - timedelta(weeks=i)

            for i in range(
                periods - 1, -1, -1
            )
        ]

    else:

        current_start = get_month_start(
            reference_date
        )

        period_starts = [
            shift_month(current_start, -i)

            for i in range(
                periods - 1, -1, -1
            )
        ]

    # 2. Retrieve daily application counts.
    daily_counts = (
        analytics_repository.get_daily_application_counts(
            db,
            start_date=period_starts[0],
            end_date_exclusive=(
                reference_date + timedelta(days=1)
            )
        )
    )

    # 3. Initialize every period with zero.
    period_counts = {
        start: 0
        for start in period_starts
    }

    # 4. Aggregate daily counts.
    for day, count in daily_counts.items():

        if interval == "weekly":

            period_start = get_week_start(day)

        else:

            period_start = get_month_start(day)

        period_counts[period_start] += count

    # 5. Build the response points.
    points = []

    for index, start in enumerate(period_starts):

        if index + 1 < len(period_starts):

            end = (
                period_starts[index + 1]
                - timedelta(days=1)
            )

        else:

            end = reference_date

        points.append(
            TrendPointResponse(
                start_date=start,
                end_date=end,
                applications=period_counts[start]
            )
        )

    # 6. Calculate summary statistics.
    total = sum(
        period_counts.values()
    )

    average = round(
        total / periods,
        2
    )

    peak_period = None

    if total > 0:

        peak_period = max(
            period_starts,
            key=lambda start: period_counts[start]
        )

    # 7. Return the structured response.
    return TrendsResponse(

        interval=interval,

        as_of=reference_date,

        periods=periods,

        total_applications=total,

        average_applications=average,

        peak_period=peak_period,

        points=points
    )

SMALL_SAMPLE_THRESHOLD = 5


def get_performance(
    db: Session,
    group_by: Literal["category", "company", "resume"]
) -> PerformanceResponse:

    rows = (
        analytics_repository.get_grouped_performance(
            db,
            group_by
        )
    )

    groups = []

    for row in rows:

        total = row["total_applications"]

        groups.append(

            PerformanceGroupResponse(

                name=row["name"],

                company_id=row["company_id"],

                total_applications=total,

                active_applications=(
                    row["active_applications"]
                ),

                responded_applications=(
                    row["responded_applications"]
                ),

                interviewed_applications=(
                    row["interviewed_applications"]
                ),

                offered_applications=(
                    row["offered_applications"]
                ),

                accepted_applications=(
                    row["accepted_applications"]
                ),

                response_rate=calculate_percentage(
                    row["responded_applications"],
                    total
                ),

                interview_rate=calculate_percentage(
                    row["interviewed_applications"],
                    total
                ),

                offer_rate=calculate_percentage(
                    row["offered_applications"],
                    total
                ),

                acceptance_rate=calculate_percentage(
                    row["accepted_applications"],
                    total
                ),

                small_sample=(
                    total < SMALL_SAMPLE_THRESHOLD
                )
            )
        )

    return PerformanceResponse(

        group_by=group_by,

        total_applications=sum(
            group.total_applications
            for group in groups
        ),

        groups=groups
    )

def get_local_day_boundaries(
    reference_date: date,
    zone: ZoneInfo
):

    local_start = datetime.combine(
        reference_date,
        time.min,
        tzinfo=zone
    )

    local_end = datetime.combine(
        reference_date + timedelta(days=1),
        time.min,
        tzinfo=zone
    )

    start_at = local_start.astimezone(
        timezone.utc
    ).replace(tzinfo=None)

    end_at = local_end.astimezone(
        timezone.utc
    ).replace(tzinfo=None)

    return start_at, end_at

def classify_follow_up(
    due_at: datetime,
    start_at: datetime,
    end_at: datetime
) -> Literal["overdue", "today", "upcoming"]:

    if due_at < start_at:
        return "overdue"

    if due_at < end_at:
        return "today"

    return "upcoming"

def get_follow_up_workload(
    db: Session,
    zone: ZoneInfo,
    as_of: date | None = None,
    limit: int = 10
) -> FollowUpWorkloadResponse:

    reference_date = (
        as_of
        or datetime.now(zone).date()
    )

    start_at, end_at = get_local_day_boundaries(
        reference_date,
        zone
    )

    metrics = (
        analytics_repository.get_follow_up_workload(
            db,
            start_at,
            end_at
        )
    )

    rows = (
        analytics_repository.get_pending_follow_up_actions(
            db,
            limit=limit
        )
    )

    actions = []

    for row in rows:

        due_at = row["due_at"]

        urgency = classify_follow_up(
            due_at,
            start_at,
            end_at
        )

        actions.append(
            FollowUpActionResponse(
                id=row["id"],
                application_id=row["application_id"],
                task=row["task"],
                job_title=row["job_title"],
                company_name=row["company_name"],
                due_at=due_at.replace(
                    tzinfo=timezone.utc
                ),
                notes=row["notes"],
                urgency=urgency
            )
        )

    return FollowUpWorkloadResponse(
        as_of=reference_date,
        timezone=zone.key,
        total_follow_ups=metrics["total_follow_ups"],
        pending=metrics["pending"],
        completed=metrics["completed"],
        overdue=metrics["overdue"],
        due_today=metrics["due_today"],
        upcoming=metrics["upcoming"],
        actions=actions
    )