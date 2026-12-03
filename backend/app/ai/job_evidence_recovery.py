from app.ai.job_description_schemas import (
    JobDescriptionProfile,
    SkillRequirement,
)

from app.ai.job_description_verifier import (
    VerificationNotice,
    normalize_for_matching,
)

from app.ai.job_skill_group_repair import (
    normalize_line,
    detect_pair_relationship,
    has_unique_qualification_line,
)

from app.services.job_description_preprocessing import (
    PreparedJobDescription,
)


SECTION_LEVELS = {
    "required_qualifications": "required",
    "preferred_qualifications": "preferred",
    "qualifications": "unspecified",
}


# ==================================================
# 1. FIND A COMPLETE SOURCE QUALIFICATION
# ==================================================


def find_replacement_evidence(
    requirement: SkillRequirement,
    prepared: PreparedJobDescription,
) -> str | None:

    # Only repair simple two-skill requirements.

    if len(requirement.skills) != 2:
        return None

    if len(requirement.evidence) != 2:
        return None

    if requirement.relationship not in {
        "all_of",
        "any_of",
    }:
        return None

    normalized_skills = [
        normalize_for_matching(skill)
        for skill in requirement.skills
    ]

    if len(set(normalized_skills)) != 2:
        return None

    normalized_source = normalize_for_matching(
        prepared.normalized_text
    )

    normalized_evidence = [
        normalize_for_matching(evidence)

        for evidence in requirement.evidence
    ]

    # Require exactly one valid quotation.

    valid_evidence = [
        evidence

        for evidence in normalized_evidence

        if evidence in normalized_source
    ]

    if len(valid_evidence) != 1:
        return None

    # Recognize the specific shared-prefix
    # expansion pattern observed in model output.

    prefix = "experience with "

    expected_fragments = {
        prefix + skill
        for skill in normalized_skills
    }

    if set(normalized_evidence) != expected_fragments:
        return None

    # Search original source lines instead of
    # constructing a new quotation.

    candidates = []

    for section in prepared.sections:

        for raw_line in section.text.splitlines():

            line = raw_line.strip()

            normalized = normalize_line(line)

            if not normalized.startswith(prefix):
                continue

            relationship = detect_pair_relationship(
                line,
                requirement.skills[0],
                requirement.skills[1],
            )

            if relationship is None:
                continue

            candidates.append((
                line,
                section.section_type,
                relationship,
            ))

    # Multiple candidate lines may indicate
    # conflicting or repeated qualifications.

    if len(candidates) != 1:
        return None

    line, section_type, relationship = candidates[0]

    relationship_type, ordered_skills = relationship

    if relationship_type != requirement.relationship:
        return None

    if SECTION_LEVELS.get(section_type) != requirement.level:
        return None

    # The valid fragment must correspond to the
    # beginning of the complete source statement.

    expected_anchor = (
        prefix
        + normalize_for_matching(ordered_skills[0])
    )

    if valid_evidence[0] != expected_anchor:
        return None

    if not has_unique_qualification_line(
        line,
        prepared,
    ):
        return None

    # Confirm that the complete replacement
    # quotation exists in the normalized source.

    if (
        normalize_for_matching(line)
        not in normalized_source
    ):
        return None

    return line


# ==================================================
# 2. REPAIR SOURCE EVIDENCE
# ==================================================


def recover_skill_evidence(
    profile: JobDescriptionProfile,
    prepared: PreparedJobDescription,
) -> tuple[
    JobDescriptionProfile,
    tuple[VerificationNotice, ...],
]:

    data = profile.model_dump(
        mode="python"
    )

    repairs = []

    for index, requirement in enumerate(
        profile.skill_requirements
    ):

        replacement = find_replacement_evidence(
            requirement,
            prepared,
        )

        if replacement is None:
            continue

        # Replace the malformed quotations with
        # one complete, original source quotation.

        data["skill_requirements"][index][
            "evidence"
        ] = [replacement]

        repairs.append(
            VerificationNotice(
                path=(
                    "raw_profile.skill_requirements"
                    f"[{index}].evidence"
                ),

                code="skill_evidence_reconstructed",

                message=(
                    "Replaced malformed split quotations "
                    "with a unique complete qualification "
                    "line from the original source."
                ),
            )
        )

    if not repairs:
        return profile, ()

    recovered_profile = (
        JobDescriptionProfile.model_validate(
            data
        )
    )

    return recovered_profile, tuple(repairs)