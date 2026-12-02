from pydantic import BaseModel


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