from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel
from app.models import ApplicationStatus

class AnalyticsOverviewResponse(BaseModel):

    total_companies: int

    total_jobs: int
    active_jobs: int

    total_applications: int
    active_applications: int
    closed_applications: int

    responded_applications: int
    interviewed_applications: int
    offered_applications: int

    application_rate: float
    response_rate: float
    interview_rate: float
    offer_rate: float

    average_response_days: float | None

class PipelineStageResponse(BaseModel):

    status: ApplicationStatus
    count: int
    percentage: float


class PipelineResponse(BaseModel):

    total_applications: int
    stages: list[PipelineStageResponse]


class ConversionStageResponse(BaseModel):

    stage: str
    label: str
    count: int
    conversion_rate: float


class ConversionResponse(BaseModel):

    total_applications: int
    stages: list[ConversionStageResponse]

class TrendPointResponse(BaseModel):

    start_date: date
    end_date: date
    applications: int


class TrendsResponse(BaseModel):

    interval: Literal["weekly", "monthly"]

    as_of: date
    periods: int

    total_applications: int
    average_applications: float

    peak_period: date | None

    points: list[TrendPointResponse]

class PerformanceGroupResponse(BaseModel):

    name: str
    company_id: int | None = None

    total_applications: int
    active_applications: int

    responded_applications: int
    interviewed_applications: int
    offered_applications: int
    accepted_applications: int

    response_rate: float
    interview_rate: float
    offer_rate: float
    acceptance_rate: float

    small_sample: bool


class PerformanceResponse(BaseModel):

    group_by: Literal["category", "company", "resume"]

    total_applications: int

    groups: list[PerformanceGroupResponse]

class FollowUpActionResponse(BaseModel):

    id: int
    application_id: int

    task: str
    job_title: str
    company_name: str

    due_at: datetime
    notes: str | None = None

    urgency: Literal["overdue", "today", "upcoming"]


class FollowUpWorkloadResponse(BaseModel):

    as_of: date
    timezone: str

    total_follow_ups: int
    pending: int
    completed: int

    overdue: int
    due_today: int
    upcoming: int

    actions: list[FollowUpActionResponse]