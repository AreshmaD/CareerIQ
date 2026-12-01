from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CompanyResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    industry: str | None = None
    website: str | None = None


class JobResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int

    title: str
    category: str | None = None
    description: str | None = None

    location: str | None = None
    work_type: str | None = None
    employment_type: str | None = None

    salary_min: int | None = None
    salary_max: int | None = None

    source: str | None = None
    job_url: str | None = None

    posted_at: datetime | None = None
    deadline: datetime | None = None

    is_active: bool
    created_at: datetime

    company: CompanyResponse