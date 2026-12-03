import re

from dataclasses import replace

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
    ExperienceRequirement,
    SkillRequirement,
)

from app.ai.job_description_verifier import (
    VerificationNotice,
    normalize_for_matching,
)

from app.ai.job_description_validation import (
    FinalJobDescriptionVerificationResult,
)

from app.ai.job_skill_group_repair import (
    normalize_line,
    has_unique_qualification_line,
)

from app.services.job_description_preprocessing import (
    PreparedJobDescription,
)


# ==================================================
# 1. NORMALIZE COMPLETE STATEMENTS
# ==================================================


def normalize_statement(text: str) -> str:

    return normalize_line(text).removesuffix(".").strip()


# ==================================================
# 2. CHECK COMPLETE TECHNICAL SKILL COVERAGE
# ==================================================


def is_complete_technical_statement(
    evidence: str,
    requirement: SkillRequirement,
) -> bool:

    text = normalize_statement(evidence)

    prefix = "experience with "

    if not text.startswith(prefix):
        return False

    body = text[len(prefix):]

    skills = [
        normalize_for_matching(skill)
        for skill in requirement.skills
    ]

    if not skills:
        return False

    if len(skills) != len(set(skills)):
        return False

    # Avoid interpreting compound skill labels
    # as independent AND / OR expressions.

    if any(
        re.search(r"\b(?:and|or)\b", skill)
        for skill in skills
    ):
        return False

    parts = re.split(
        r"\s+(and|or)\s+",
        body,
    )

    source_skills = parts[::2]
    connectors = parts[1::2]

    # Every skill in the statement must be
    # represented exactly once in the group.

    if sorted(source_skills) != sorted(skills):
        return False

    if not connectors:

        return (
            len(skills) == 1
            and requirement.relationship == "single"
        )

    connector_types = set(connectors)

    if connector_types == {"and"}:

        return requirement.relationship == "all_of"

    if connector_types == {"or"}:

        return requirement.relationship == "any_of"

    # Preserve the existing ambiguity classification.
    # This does not resolve mixed AND / OR semantics.

    if connector_types == {"and", "or"}:

        return requirement.relationship == "unspecified"

    return False


# ==================================================
# 3. DETECT REDUNDANT EXPERIENCE RECORDS
# ==================================================


def is_redundant_technical_experience(
    experience: ExperienceRequirement,
    skill: SkillRequirement,
    prepared: PreparedJobDescription,
) -> bool:

    # Always preserve explicit experience durations.

    if (
        experience.minimum_years is not None
        or experience.maximum_years is not None
    ):
        return False

    # Require the same verified requirement level.

    if experience.level != skill.level:
        return False

    # Only handle simple records with one
    # complete source quotation each.

    if (
        len(experience.evidence) != 1
        or len(skill.evidence) != 1
    ):
        return False

    experience_evidence = experience.evidence[0]

    skill_evidence = skill.evidence[0]

    if (
        normalize_line(experience_evidence)
        != normalize_line(skill_evidence)
    ):
        return False

    # Ensure the experience description does not
    # contain information beyond its evidence.

    if (
        normalize_statement(experience.description)
        != normalize_statement(experience_evidence)
    ):
        return False

    if not has_unique_qualification_line(
        experience_evidence,
        prepared,
    ):
        return False

    return is_complete_technical_statement(
        experience_evidence,
        skill,
    )


# ==================================================
# 4. DEDUPLICATE VERIFIED QUALIFICATIONS
# ==================================================


def deduplicate_technical_experience(
    result: FinalJobDescriptionVerificationResult,
    prepared: PreparedJobDescription,
) -> FinalJobDescriptionVerificationResult:

    profile = result.profile

    retained = []
    repairs = list(result.repairs)

    removed_count = 0

    for index, experience in enumerate(
        profile.experience_requirements
    ):

        matching_skills = [
            skill

            for skill in profile.skill_requirements

            if is_redundant_technical_experience(
                experience,
                skill,
                prepared,
            )
        ]

        # Remove only when one unambiguous,
        # complete skill group covers the record.

        if len(matching_skills) != 1:

            retained.append(experience)

            continue

        removed_count += 1

        repairs.append(
            VerificationNotice(
                path=(
                    "verified.experience_requirements"
                    f"[{index}]"
                ),

                code=(
                    "redundant_technical_experience_removed"
                ),

                message=(
                    "Removed a redundant experience "
                    "record already fully represented "
                    "by a verified technical skill group."
                ),
            )
        )

    if removed_count == 0:
        return result

    profile_data = profile.model_dump(
        mode="python"
    )

    profile_data["experience_requirements"] = [
        requirement.model_dump(mode="python")

        for requirement in retained
    ]

    deduplicated_profile = (
        JobDescriptionProfile.model_validate(
            profile_data
        )
    )

    return replace(
        result,
        profile=deduplicated_profile,
        repairs=tuple(repairs),
    )