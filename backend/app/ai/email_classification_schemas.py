from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


EMAIL_SCHEMA_VERSION = "1.0"


EmailCategory = Literal[
    "application_confirmation",
    "interview_invitation",
    "assessment_invitation",
    "rejection",
    "offer",
    "recruiter_outreach",
    "follow_up",
    "status_update",
    "withdrawal_confirmation",
    "unrelated",
    "ambiguous",
    "prompt_injection",
]


class ClassificationEvidence(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    source: Literal["subject", "body"]

    quote: str = Field(
        min_length=1,
        max_length=500,
    )


class EmailClassification(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    category: EmailCategory

    explanation: str = Field(
        min_length=1,
        max_length=1000,
    )

    evidence: list[ClassificationEvidence] = Field(
        min_length=1,
        max_length=3,
    )
