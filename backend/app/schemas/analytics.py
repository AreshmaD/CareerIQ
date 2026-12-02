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