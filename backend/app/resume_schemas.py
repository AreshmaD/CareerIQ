from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.services.resume_files import (
    MAX_FILE_SIZE,
    SUPPORTED_TYPES,
    validate_filename,
)

from app.ai.resume_schemas import (
    ResumeProfile as AIResumeProfile,
)


class ResumeCreate(BaseModel):
    """Internal metadata used to create a resume record."""

    model_config = ConfigDict(extra="forbid")

    original_filename: str = Field(
        min_length=1,
        max_length=255,
    )

    storage_key: str = Field(
        pattern=r"^[0-9a-f]{32}\.(pdf|docx)$",
    )

    extension: Literal[".pdf", ".docx"]

    content_type: str = Field(
        min_length=1,
        max_length=100,
    )

    size_bytes: int = Field(
        gt=0,
        le=MAX_FILE_SIZE,
    )

    sha256: str = Field(
        pattern=r"^[0-9a-f]{64}$",
    )

    @field_validator("original_filename")
    @classmethod
    def check_filename(cls, value: str) -> str:
        return validate_filename(value)

    @model_validator(mode="after")
    def check_document_type(self):
        if (
            Path(self.original_filename).suffix.lower()
            != self.extension
        ):
            raise ValueError(
                "Filename extension does not match document type."
            )

        if (
            Path(self.storage_key).suffix
            != self.extension
        ):
            raise ValueError(
                "Storage key extension does not match document type."
            )

        if (
            self.content_type
            != SUPPORTED_TYPES[self.extension]
        ):
            raise ValueError(
                "Content type does not match document extension."
            )

        return self


class ResumeRead(BaseModel):
    """Public resume metadata returned by the API."""

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: int
    original_filename: str
    extension: Literal[".pdf", ".docx"]
    content_type: str
    size_bytes: int
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def normalize_timestamp(
        cls,
        value: datetime,
    ) -> datetime:
        if value.tzinfo is None:
            return value.replace(
                tzinfo=timezone.utc
            )

        return value.astimezone(timezone.utc)

class ResumeExtractionRead(BaseModel):
    """Public response for a saved resume extraction."""

    model_config = ConfigDict(
        from_attributes=True,
    )

    id: int
    resume_id: int

    pipeline_version: str

    source_format: Literal["pdf", "docx"]
    extraction_method: str

    normalized_text: str

    page_count: int | None
    pages_with_text: int | None

    raw_character_count: int
    character_count: int
    word_count: int

    alphanumeric_ratio: float = Field(
        ge=0,
        le=1,
    )

    quality_status: Literal[
        "ok",
        "review_required",
    ]

    quality_warnings: list[str]

    extracted_at: datetime

    @field_validator("extracted_at")
    @classmethod
    def normalize_timestamp(
        cls,
        value: datetime,
    ) -> datetime:

        if value.tzinfo is None:
            return value.replace(
                tzinfo=timezone.utc
            )

        return value.astimezone(timezone.utc)

class VerificationIssueRead(BaseModel):
    path: str
    code: str
    message: str


class VerificationReportRead(BaseModel):

    checked_items: int = Field(ge=0)

    retained_items: int = Field(ge=0)

    excluded_items: int = Field(ge=0)

    retention_rate: float = Field(
        ge=0,
        le=1,
    )

    issues: list[VerificationIssueRead]

    repairs: list[VerificationIssueRead] = Field(
        default_factory=list,
    )

class ResumeProfileRead(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: int

    extraction_id: int

    model_name: str

    schema_version: str

    prompt_version: str

    verification_version: str

    profile_json: AIResumeProfile

    verification_json: VerificationReportRead

    verification_status: Literal[
        "ok",
        "review_required",
    ]

    eligible_for_matching: bool

    parsed_at: datetime

    @field_validator("parsed_at")
    @classmethod
    def normalize_timestamp(
        cls,
        value: datetime,
    ) -> datetime:

        if value.tzinfo is None:
            return value.replace(
                tzinfo=timezone.utc
            )

        return value.astimezone(
            timezone.utc
        )