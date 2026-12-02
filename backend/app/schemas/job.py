from datetime import datetime

from pydantic import ( BaseModel,
    ConfigDict,Field,
    HttpUrl,
    field_validator,
    model_validator
)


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

class JobCreate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    company_id: int = Field(gt=0)

    title: str = Field(
        min_length=1,
        max_length=200
    )

    category: str | None = Field(
        default=None,
        max_length=100
    )

    description: str | None = None

    location: str | None = None
    work_type: str | None = None
    employment_type: str | None = None

    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)

    source: str | None = None
    job_url: HttpUrl | None = None

    posted_at: datetime | None = None
    deadline: datetime | None = None

    is_active: bool = True

    @field_validator("work_type")
    @classmethod
    def validate_work_type(cls, value):

        if value is None:
            return value

        value = value.lower()

        if value not in {"remote", "hybrid", "onsite"}:
            raise ValueError(
                "Work type must be remote, hybrid or onsite"
            )

        return value

    @field_validator("posted_at", "deadline")
    @classmethod
    def normalize_datetime(cls, value):

        if value is not None and value.tzinfo is not None:
            return value.astimezone(
                timezone.utc
            ).replace(tzinfo=None)

        return value

    @model_validator(mode="after")
    def validate_job(self):

        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_min > self.salary_max
        ):
            raise ValueError(
                "Minimum salary cannot exceed maximum salary"
            )

        if (
            self.posted_at is not None
            and self.deadline is not None
            and self.deadline < self.posted_at
        ):
            raise ValueError(
                "Deadline cannot be before the posting date"
            )

        return self