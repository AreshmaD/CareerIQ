from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


JOB_DESCRIPTION_SCHEMA_VERSION = "1.0"


# ==================================================
# 1. REUSABLE DATA TYPES
# ==================================================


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
        max_length=2000,
    ),
]


EvidenceQuote = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=2000,
    ),
]


YearsOfExperience = Annotated[
    float,
    Field(
        ge=0,
        allow_inf_nan=False,
    ),
]


RequirementLevel = Literal[
    "required",
    "preferred",
    "unspecified",
]


SkillRelationship = Literal[
    "single",
    "all_of",
    "any_of",
    "unspecified",
]


# ==================================================
# 2. BASE SCHEMAS
# ==================================================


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


# ==================================================
# 3. SKILL REQUIREMENTS
# ==================================================


class SkillRequirement(EvidenceRecord):

    skills: list[ShortText] = Field(
        min_length=1,
        max_length=20,
    )

    relationship: SkillRelationship

    level: RequirementLevel

    @model_validator(mode="after")
    def validate_skill_group(self):

        if (
            self.relationship == "single"
            and len(self.skills) != 1
        ):
            raise ValueError(
                "A single skill requirement must "
                "contain exactly one skill."
            )

        if (
            self.relationship in {"all_of", "any_of"}
            and len(self.skills) < 2
        ):
            raise ValueError(
                "Grouped skill requirements must "
                "contain at least two skills."
            )

        normalized = [
            " ".join(skill.casefold().split())
            for skill in self.skills
        ]

        if len(normalized) != len(set(normalized)):
            raise ValueError(
                "Duplicate skills are not allowed "
                "within a requirement group."
            )

        return self


# ==================================================
# 4. EXPERIENCE REQUIREMENTS
# ==================================================


class ExperienceRequirement(EvidenceRecord):

    description: LongText

    minimum_years: YearsOfExperience | None

    maximum_years: YearsOfExperience | None

    level: RequirementLevel

    @model_validator(mode="after")
    def validate_year_range(self):

        if (
            self.minimum_years is not None
            and self.maximum_years is not None
            and self.minimum_years > self.maximum_years
        ):
            raise ValueError(
                "Minimum experience cannot exceed "
                "maximum experience."
            )

        return self


# ==================================================
# 5. EDUCATION REQUIREMENTS
# ==================================================


class EducationRequirement(EvidenceRecord):

    description: LongText

    degree: ShortText | None

    field_of_study: ShortText | None

    accepts_equivalent_experience: bool | None

    level: RequirementLevel


# ==================================================
# 6. CERTIFICATION REQUIREMENTS
# ==================================================


class CertificationRequirement(EvidenceRecord):

    name: ShortText

    issuer: ShortText | None

    level: RequirementLevel


# ==================================================
# 7. OTHER QUALIFICATIONS
# ==================================================


class OtherQualification(EvidenceRecord):

    description: LongText

    level: RequirementLevel


# ==================================================
# 8. COMPLETE JOB DESCRIPTION PROFILE
# ==================================================


class JobDescriptionProfile(StrictSchema):

    job_title: SourcedText | None

    company: SourcedText | None

    location: SourcedText | None

    employment_type: SourcedText | None

    work_arrangement: SourcedText | None

    summary: SourcedText | None

    responsibilities: list[SourcedText] = Field(
        max_length=50,
    )

    skill_requirements: list[SkillRequirement] = Field(
        max_length=150,
    )

    experience_requirements: list[
        ExperienceRequirement
    ] = Field(
        max_length=30,
    )

    education_requirements: list[
        EducationRequirement
    ] = Field(
        max_length=20,
    )

    certification_requirements: list[
        CertificationRequirement
    ] = Field(
        max_length=30,
    )

    other_qualifications: list[
        OtherQualification
    ] = Field(
        max_length=50,
    )