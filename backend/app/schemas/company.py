from pydantic import BaseModel, Field, HttpUrl, ConfigDict


class CompanyCreate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    name: str = Field(min_length=1, max_length=200)

    website: HttpUrl | None = None

    industry: str | None = Field(
        default=None,
        max_length=100
    )