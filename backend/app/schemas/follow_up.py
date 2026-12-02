from datetime import datetime, timezone

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator
)


def normalize_datetime(value):

    if value is not None and value.tzinfo is not None:

        return value.astimezone(
            timezone.utc
        ).replace(tzinfo=None)

    return value


class FollowUpCreate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    application_id: int = Field(gt=0)

    task: str = Field(
        min_length=1,
        max_length=300
    )

    due_at: datetime

    notes: str | None = Field(
        default=None,
        max_length=10000
    )

    @field_validator("due_at")
    @classmethod
    def validate_due_at(cls, value):

        return normalize_datetime(value)


class FollowUpUpdate(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    task: str | None = Field(
        default=None,
        min_length=1,
        max_length=300
    )

    due_at: datetime | None = None

    completed: bool | None = None

    notes: str | None = Field(
        default=None,
        max_length=10000
    )

    @field_validator("due_at")
    @classmethod
    def validate_due_at(cls, value):

        return normalize_datetime(value)

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:

            raise ValueError(
                "At least one field must be provided"
            )

        for field in ("task", "due_at", "completed"):

            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):

                raise ValueError(
                    f"{field} cannot be null"
                )

        return self


class FollowUpResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: int
    application_id: int

    task: str
    due_at: datetime

    completed: bool
    completed_at: datetime | None = None

    notes: str | None = None

    created_at: datetime