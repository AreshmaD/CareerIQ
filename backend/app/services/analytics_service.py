from sqlalchemy.orm import Session

from app.repositories import analytics_repository

from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    PipelineStageResponse,
    PipelineResponse,
    ConversionStageResponse,
    ConversionResponse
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