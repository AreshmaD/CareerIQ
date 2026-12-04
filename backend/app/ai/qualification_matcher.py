from dataclasses import dataclass
from typing import Literal

from app.ai.embedding_client import EmbeddingClient

from app.ai.skill_matcher import (
    SkillMatch,
    match_skills,
)

from app.ai.skill_normalizer import normalize_skill


QUALIFICATION_MATCHING_VERSION = "1.0"


QualificationStatus = Literal[
    "satisfied",
    "not_evidenced",
    "uncertain",
]


# ================================================
# RESULT MODELS
# ================================================

@dataclass(frozen=True)
class SkillGroupResult:

    skills: tuple[str, ...]

    relationship: str

    level: str

    status: QualificationStatus

    matches: tuple[SkillMatch, ...]

    job_evidence: tuple[str, ...]

    resume_evidence: tuple[tuple[str, str], ...]

    explanation: str


@dataclass(frozen=True)
class ManualQualificationResult:

    category: str

    level: str

    status: QualificationStatus

    requirement: dict

    candidate_evidence: tuple[dict, ...]

    explanation: str


@dataclass(frozen=True)
class QualificationResult:

    skill_groups: tuple[SkillGroupResult, ...]

    other_requirements: tuple[
        ManualQualificationResult, ...
    ]

    @property
    def required_skill_groups(self):

        return tuple(
            group
            for group in self.skill_groups
            if group.level == "required"
        )

    @property
    def preferred_skill_groups(self):

        return tuple(
            group
            for group in self.skill_groups
            if group.level == "preferred"
        )

    @property
    def unspecified_skill_groups(self):

        return tuple(
            group
            for group in self.skill_groups
            if group.level == "unspecified"
        )


# ================================================
# EVALUATE AND / OR RELATIONSHIPS
# ================================================

def evaluate_skill_relationship(
    relationship: str,
    matches: tuple[SkillMatch, ...],
) -> tuple[QualificationStatus, str]:

    if not matches:

        return (
            "uncertain",
            "No skills were available in the "
            "requirement group.",
        )

    equivalent_count = sum(
        match.is_equivalent
        for match in matches
    )

    candidate_count = sum(
        match.match_type == "semantic_candidate"
        for match in matches
    )

    if relationship == "single":

        if len(matches) != 1:

            return (
                "uncertain",
                "Invalid single-skill relationship.",
            )

        if equivalent_count == 1:

            return (
                "satisfied",
                "An exact or equivalent skill "
                "was found.",
            )

        if candidate_count == 1:

            return (
                "uncertain",
                "A semantic candidate was found, "
                "but equivalence is not established.",
            )

        return (
            "not_evidenced",
            "The required skill was not "
            "established by the resume.",
        )

    if relationship == "all_of":

        if len(matches) < 2:

            return (
                "uncertain",
                "An AND group must contain "
                "multiple skills.",
            )

        if equivalent_count == len(matches):

            return (
                "satisfied",
                "All skills in the AND group "
                "were matched.",
            )

        if any(
            match.match_type == "no_match"
            for match in matches
        ):

            return (
                "not_evidenced",
                "At least one skill in the "
                "AND group was not evidenced.",
            )

        return (
            "uncertain",
            "Some skills have only potential "
            "semantic matches.",
        )

    if relationship == "any_of":

        if len(matches) < 2:

            return (
                "uncertain",
                "An OR group must contain "
                "multiple skills.",
            )

        if equivalent_count > 0:

            return (
                "satisfied",
                "At least one alternative skill "
                "was matched.",
            )

        if candidate_count > 0:

            return (
                "uncertain",
                "Potential alternatives were "
                "found, but none were equivalent.",
            )

        return (
            "not_evidenced",
            "None of the alternative skills "
            "were evidenced.",
        )

    return (
        "uncertain",
        "The skill relationship could not "
        "be safely established.",
    )


# ================================================
# MATCH STRUCTURED SKILL REQUIREMENTS
# ================================================

def evaluate_skill_groups(
    resume_profile,
    job_profile,
    client: EmbeddingClient | None = None,
) -> tuple[SkillGroupResult, ...]:

    requirements = job_profile.skill_requirements

    resume_skills = [
        item.value
        for item in resume_profile.skills
    ]

    required_skills = [
        skill
        for requirement in requirements
        for skill in requirement.skills
    ]

    # One matching operation for all skill groups.

    matches = match_skills(
        required_skills=required_skills,
        resume_skills=resume_skills,
        client=client,
    )

    match_index = {
        normalize_skill(match.required_skill): match
        for match in matches
    }

    results = []

    for requirement in requirements:

        group_matches = tuple(
            match_index[normalize_skill(skill)]
            for skill in requirement.skills
        )

        status, explanation = (
            evaluate_skill_relationship(
                requirement.relationship,
                group_matches,
            )
        )

        # Duplicate skills do not establish a
        # valid multi-skill requirement.

        normalized_group = {
            normalize_skill(skill)
            for skill in requirement.skills
        }

        if len(normalized_group) != len(
            requirement.skills
        ):

            status = "uncertain"

            explanation = (
                "The requirement group contains "
                "duplicate skills."
            )

        matched_names = {
            normalize_skill(match.resume_skill)
            for match in group_matches
            if match.resume_skill is not None
        }

        resume_evidence = tuple(
            (item.value, item.evidence)
            for item in resume_profile.skills
            if normalize_skill(item.value)
            in matched_names
        )

        results.append(
            SkillGroupResult(
                skills=tuple(requirement.skills),

                relationship=(
                    requirement.relationship
                ),

                level=requirement.level,

                status=status,

                matches=group_matches,

                job_evidence=tuple(
                    requirement.evidence
                ),

                resume_evidence=resume_evidence,

                explanation=explanation,
            )
        )

    return tuple(results)


# ================================================
# CONSERVATIVE EDUCATION AND CERTIFICATION
# EVIDENCE COMPARISON
# ================================================

def same_text(first, second) -> bool:

    if not isinstance(first, str):
        return False

    if not isinstance(second, str):
        return False

    if not first.strip() or not second.strip():
        return False

    return (
        normalize_skill(first)
        == normalize_skill(second)
    )


def find_education_evidence(
    requirement: dict,
    resume_profile,
) -> tuple[dict, ...]:

    candidates = []

    required_degree = requirement.get("degree")

    required_field = requirement.get(
        "field_of_study"
    )

    for record in resume_profile.education:

        education = record.model_dump(mode="json")

        if required_degree and not same_text(
            required_degree,
            education.get("degree"),
        ):

            continue

        if required_field and not same_text(
            required_field,
            education.get("field_of_study"),
        ):

            continue

        if not required_degree and not required_field:

            continue

        candidates.append(education)

    return tuple(candidates)


def find_certification_evidence(
    requirement: dict,
    resume_profile,
) -> tuple[dict, ...]:

    candidates = []

    for record in resume_profile.certifications:

        certification = record.model_dump(
            mode="json"
        )

        if not same_text(
            requirement.get("name"),
            certification.get("name"),
        ):

            continue

        required_issuer = requirement.get("issuer")

        if required_issuer and not same_text(
            required_issuer,
            certification.get("issuer"),
        ):

            continue

        candidates.append(certification)

    return tuple(candidates)


# ================================================
# NON-SKILL QUALIFICATIONS
# ================================================

def evaluate_other_requirements(
    resume_profile,
    job_profile,
) -> tuple[ManualQualificationResult, ...]:

    results = []

    for requirement in (
        job_profile.experience_requirements
    ):

        results.append(
            ManualQualificationResult(
                category="experience",

                level=requirement.level,

                status="uncertain",

                requirement=requirement.model_dump(
                    mode="json"
                ),

                candidate_evidence=(),

                explanation=(
                    "Relevant experience duration "
                    "requires review. Skill presence "
                    "and employment dates alone "
                    "do not establish years of "
                    "experience in a specific area."
                ),
            )
        )

    for requirement in (
        job_profile.education_requirements
    ):

        data = requirement.model_dump(mode="json")

        candidates = find_education_evidence(
            data,
            resume_profile,
        )

        explanation = (
            "Matching education information was "
            "found. Completion and qualification "
            "equivalence require confirmation."
            if candidates
            else
            "No exact education evidence was found. "
            "Degree hierarchy, related fields and "
            "equivalent experience require review."
        )

        results.append(
            ManualQualificationResult(
                category="education",

                level=requirement.level,

                status="uncertain",

                requirement=data,

                candidate_evidence=candidates,

                explanation=explanation,
            )
        )

    for requirement in (
        job_profile.certification_requirements
    ):

        data = requirement.model_dump(mode="json")

        candidates = find_certification_evidence(
            data,
            resume_profile,
        )

        results.append(
            ManualQualificationResult(
                category="certification",

                level=requirement.level,

                status="uncertain",

                requirement=data,

                candidate_evidence=candidates,

                explanation=(
                    "Certification evidence was "
                    "found. Credential validity "
                    "requires confirmation."
                    if candidates
                    else
                    "No exact certification "
                    "evidence was found."
                ),
            )
        )

    for requirement in (
        job_profile.other_qualifications
    ):

        results.append(
            ManualQualificationResult(
                category="other",

                level=requirement.level,

                status="uncertain",

                requirement=requirement.model_dump(
                    mode="json"
                ),

                candidate_evidence=(),

                explanation=(
                    "This qualification requires "
                    "individual review."
                ),
            )
        )

    return tuple(results)


# ================================================
# COMPLETE QUALIFICATION EVALUATOR
# ================================================

def evaluate_qualifications(
    resume_profile,
    job_profile,
    client: EmbeddingClient | None = None,
) -> QualificationResult:

    skill_groups = evaluate_skill_groups(
        resume_profile=resume_profile,
        job_profile=job_profile,
        client=client,
    )

    other_requirements = (
        evaluate_other_requirements(
            resume_profile=resume_profile,
            job_profile=job_profile,
        )
    )

    return QualificationResult(
        skill_groups=skill_groups,
        other_requirements=other_requirements,
    )