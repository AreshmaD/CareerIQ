from fastapi import APIRouter, Depends,Query, HTTPException

from sqlalchemy.orm import Session

from app.database import get_db
from datetime import date
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    PipelineResponse,
    ConversionResponse,
    TrendsResponse,
    PerformanceResponse,
     FollowUpWorkloadResponse
)


from app.services import analytics_service


router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"]
)


@router.get(
    "/overview",
    response_model=AnalyticsOverviewResponse
)
def get_overview(
    db: Session = Depends(get_db)
):

    return analytics_service.get_overview(db)

@router.get(
    "/pipeline",
    response_model=PipelineResponse
)
def get_pipeline(
    db: Session = Depends(get_db)
):

    return analytics_service.get_pipeline(db)


@router.get(
    "/conversions",
    response_model=ConversionResponse
)
def get_conversions(
    db: Session = Depends(get_db)
):

    return analytics_service.get_conversions(db)

@router.get(
    "/trends",
    response_model=TrendsResponse
)
def get_trends(

    interval: Literal[
        "weekly", "monthly"
    ] = "weekly",

    periods: int = Query(
        default=12,
        ge=1,
        le=52
    ),

    as_of: date | None = None,

    db: Session = Depends(get_db)
):

    if as_of is not None and not (
        date(1900, 1, 1)
        <= as_of
        <= date(9998, 12, 31)
    ):

        raise HTTPException(
            status_code=422,
            detail="Reference date is outside supported range"
        )

    return analytics_service.get_trends(

        db=db,

        interval=interval,

        periods=periods,

        as_of=as_of
    )

@router.get(
    "/categories",
    response_model=PerformanceResponse
)
def get_category_performance(
    db: Session = Depends(get_db)
):

    return analytics_service.get_performance(
        db,
        group_by="category"
    )


@router.get(
    "/companies",
    response_model=PerformanceResponse
)
def get_company_performance(
    db: Session = Depends(get_db)
):

    return analytics_service.get_performance(
        db,
        group_by="company"
    )

@router.get(
    "/resumes",
    response_model=PerformanceResponse
)
def get_resume_performance(
    db: Session = Depends(get_db)
):

    return analytics_service.get_performance(
        db,
        group_by="resume"
    )

@router.get(
    "/follow-ups",
    response_model=FollowUpWorkloadResponse
)
def get_follow_up_workload(

    timezone_name: str = Query(
        default="America/Chicago",
        min_length=1,
        max_length=100
    ),

    as_of: date | None = None,

    limit: int = Query(
        default=10,
        ge=1,
        le=100
    ),

    db: Session = Depends(get_db)
):

    try:

        zone = ZoneInfo(timezone_name)

    except (ZoneInfoNotFoundError, ValueError) as exc:

        raise HTTPException(
            status_code=422,
            detail="Invalid timezone"
        ) from exc

    if as_of is not None and not (
        date(1900, 1, 1)
        <= as_of
        <= date(9998, 12, 31)
    ):

        raise HTTPException(
            status_code=422,
            detail="Reference date is outside supported range"
        )

    return analytics_service.get_follow_up_workload(
        db=db,
        zone=zone,
        as_of=as_of,
        limit=limit
    )