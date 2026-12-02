from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


RESUME_SCHEMA_VERSION = "1.0"


ShortText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=250,
    ),
]


LongText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=1000,
    ),
]


EvidenceQuote = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=1200,
    ),
]


DateText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=80,
    ),
]


class StrictSchema(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )


class SourcedText(StrictSchema):
    value: LongText

    evidence: EvidenceQuote


class EvidenceRecord(StrictSchema):
    evidence: list[EvidenceQuote] = Field(
        min_length=1,
        max_length=10,
    )

class ContactInformation(StrictSchema):
    full_name: SourcedText | None

    email: SourcedText | None

    phone: SourcedText | None

    location: SourcedText | None

    linkedin: SourcedText | None

    github: SourcedText | None

    portfolio: SourcedText | None

class WorkExperience(EvidenceRecord):
    employer: ShortText | None

    job_title: ShortText | None

    location: ShortText | None

    start_date: DateText | None

    end_date: DateText | None

    highlights: list[LongText] = Field(
        max_length=20,
    )

    technologies: list[ShortText] = Field(
        max_length=50,
    )

    @model_validator(mode="after")
    def validate_identity(self):

        if (
            self.employer is None
            and self.job_title is None
        ):
            raise ValueError(
                "Work experience requires "
                "an employer or job title."
            )

        return self

class Education(EvidenceRecord):
    institution: ShortText | None

    degree: ShortText | None

    field_of_study: ShortText | None

    start_date: DateText | None

    end_date: DateText | None

    gpa: ShortText | None

    @model_validator(mode="after")
    def validate_identity(self):

        if not any([
            self.institution,
            self.degree,
            self.field_of_study,
        ]):
            raise ValueError(
                "Education requires an institution, "
                "degree or field of study."
            )

        return self

class ResumeProject(EvidenceRecord):
    name: ShortText

    description: LongText | None

    technologies: list[ShortText] = Field(
        max_length=50,
    )

    highlights: list[LongText] = Field(
        max_length=15,
    )

    url: ShortText | None

class Certification(EvidenceRecord):
    name: ShortText

    issuer: ShortText | None

    issue_date: DateText | None

    expiration_date: DateText | None

    credential_url: ShortText | None

class ResumeProfile(StrictSchema):

    contact: ContactInformation

    headline: SourcedText | None

    summary: SourcedText | None

    skills: list[SourcedText] = Field(
        max_length=150,
    )

    work_experience: list[WorkExperience] = Field(
        max_length=30,
    )

    education: list[Education] = Field(
        max_length=15,
    )

    projects: list[ResumeProject] = Field(
        max_length=30,
    )

    certifications: list[Certification] = Field(
        max_length=30,
    )

    languages: list[SourcedText] = Field(
        max_length=20,
    )

