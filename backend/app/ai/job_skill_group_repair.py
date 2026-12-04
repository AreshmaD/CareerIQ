import re

from collections import defaultdict
from dataclasses import replace

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
    SkillRequirement,
)

from app.ai.job_description_verifier import (
    VerificationNotice,
    normalize_for_matching,
)

from app.ai.job_description_validation import (
    FinalJobDescriptionVerificationResult,
)

from app.services.job_description_preprocessing import (
    PreparedJobDescription,
)


QUALIFICATION_SECTIONS = {
    "required_qualifications",
    "preferred_qualifications",
    "qualifications",
}


# ==================================================
# 1. NORMALIZE EVIDENCE LINES
# ==================================================


def normalize_line(text: str) -> str:

    text = normalize_for_matching(text)

    text = re.sub(
        r"^(?:[-*•]\s+|\d+[.)]\s+)",
        "",
        text,
    )

    return text.strip()


# ==================================================
# 2. VERIFY UNIQUE QUALIFICATION CONTEXT
# ==================================================


def has_unique_qualification_line(
    evidence: str,
    prepared: PreparedJobDescription,
) -> bool:

    target = normalize_line(evidence)

    matches = []

    for section in prepared.sections:

        for line in section.text.splitlines():

            if normalize_line(line) == target:

                matches.append(
                    section.section_type
                )

    return (
        len(matches) == 1
        and matches[0] in QUALIFICATION_SECTIONS
    )


# ==================================================
# 3. DETECT EXPLICIT SKILL RELATIONSHIP
# ==================================================


def detect_pair_relationship(
    evidence: str,
    first_skill: str,
    second_skill: str,
) -> tuple[str, list[str]] | None:

    text = normalize_line(evidence)

    prefix = (
        r"(?:experience with|knowledge of|"
        r"familiarity with|proficiency in|"
        r"skills in)\s+"
    )

    orders = [
        (first_skill, second_skill),
        (second_skill, first_skill),
    ]

    for first, second in orders:

        first_normalized = (
            normalize_for_matching(first)
        )

        second_normalized = (
            normalize_for_matching(second)
        )

        # Do not interpret compound skill names
        # as simple independent skill labels.

        if any(
            re.search(r"\b(?:and|or)\b", skill)
            for skill in (
                first_normalized,
                second_normalized,
            )
        ):
            continue

        pattern = (
            prefix
            + re.escape(first_normalized)
            + r"\s+(and|or)\s+"
            + re.escape(second_normalized)
            + r"[.]?"
        )

        match = re.fullmatch(
            pattern,
            text,
        )

        if match is None:
            continue

        relationship = (
            "all_of"
            if match.group(1) == "and"
            else "any_of"
        )

        return relationship, [first, second]

    return None


# ==================================================
# 4. REPAIR SPLIT SKILL GROUPS
# ==================================================


def repair_split_skill_groups(
    result: FinalJobDescriptionVerificationResult,
    prepared: PreparedJobDescription,
) -> FinalJobDescriptionVerificationResult:

    requirements = result.profile.skill_requirements

    evidence_groups = defaultdict(set)

    for index, requirement in enumerate(
        requirements
    ):

        for evidence in requirement.evidence:

            evidence_groups[
                normalize_line(evidence)
            ].add(index)

    replacements = {}
    removed_indices = set()

    repairs = list(result.repairs)
    issues = list(result.issues)

    for indices in evidence_groups.values():

        if len(indices) != 2:
            continue

        first_index, second_index = sorted(
            indices
        )

        if (
            first_index in removed_indices
            or second_index in removed_indices
            or first_index in replacements
            or second_index in replacements
        ):
            continue

        first = requirements[first_index]
        second = requirements[second_index]

        # Only reconstruct independent singleton
        # requirements with one quotation each.

        if not (
            len(first.skills) == 1
            and len(second.skills) == 1
            and first.relationship == "single"
            and second.relationship == "single"
            and len(first.evidence) == 1
            and len(second.evidence) == 1
        ):
            continue

        first_skill = first.skills[0]
        second_skill = second.skills[0]

        if (
            normalize_for_matching(first_skill)
            == normalize_for_matching(second_skill)
        ):
            continue

        evidence = first.evidence[0]

        path = (
            "verified.skill_requirements"
            f"[{first_index},{second_index}]"
        )

        relationship = detect_pair_relationship(
            evidence,
            first_skill,
            second_skill,
        )

        safe_to_merge = (
            first.level == second.level
            and has_unique_qualification_line(
                evidence,
                prepared,
            )
            and relationship is not None
        )

        if not safe_to_merge:

            issues.append(
                VerificationNotice(
                    path=path,
                    code=(
                        "shared_skill_evidence_"
                        "requires_review"
                    ),
                    message=(
                        "Independent skill requirements "
                        "share evidence, but their "
                        "relationship could not be "
                        "safely reconstructed."
                    ),
                )
            )

            continue

        relationship_type, ordered_skills = (
            relationship
        )

        merged = SkillRequirement.model_validate({
            "skills": ordered_skills,
            "relationship": relationship_type,
            "level": first.level,
            "evidence": [evidence],
        })

        replacements[first_index] = merged
        removed_indices.add(second_index)

        repairs.append(
            VerificationNotice(
                path=path,
                code="split_skill_group_reconstructed",
                message=(
                    "Reconstructed independent skill "
                    f"records as '{relationship_type}' "
                    "using their shared source evidence."
                ),
            )
        )

    if not replacements and not (
        len(issues) != len(result.issues)
    ):
        return result

    repaired_requirements = [
        replacements.get(index, requirement)

        for index, requirement in enumerate(
            requirements
        )

        if index not in removed_indices
    ]

    profile_data = result.profile.model_dump(
        mode="python"
    )

    profile_data["skill_requirements"] = [
        requirement.model_dump(mode="python")
        for requirement in repaired_requirements
    ]

    repaired_profile = (
        JobDescriptionProfile.model_validate(
            profile_data
        )
    )

    return replace(
        result,
        profile=repaired_profile,
        repairs=tuple(repairs),
        issues=tuple(issues),
    )

def flag_incomplete_singleton_groups(
    result: FinalJobDescriptionVerificationResult,
    prepared: PreparedJobDescription,
) -> FinalJobDescriptionVerificationResult:

    issues = list(result.issues)

    for index, requirement in enumerate(
        result.profile.skill_requirements
    ):

        # Only examine singleton skill groups.
        if (
            len(requirement.skills) != 1
            or requirement.relationship != "single"
        ):
            continue

        skill = normalize_for_matching(
            requirement.skills[0]
        )

        for evidence in requirement.evidence:

            # Require a complete, unique qualification line.
            if not has_unique_qualification_line(
                evidence,
                prepared,
            ):
                continue

            text = normalize_line(evidence)

            match = re.fullmatch(
                r"(?:experience with|knowledge of|"
                r"familiarity with|proficiency in|"
                r"skills in)\s+(.+)",
                text,
            )

            if match is None:
                continue

            body = match.group(1).removesuffix(".").strip()

            # Preserve a complete compound skill label.
            if body == skill:
                continue

            parts = re.split(
                r"\s+(?:and|or)\s+",
                body,
            )

            # Detect simple two-part requirements where
            # only one part was extracted.
            if (
                len(parts) != 2
                or skill not in parts
                or len(set(parts)) != 2
            ):
                continue

            notice = VerificationNotice(
                path=f"verified.skill_requirements[{index}]",

                code="incomplete_skill_group",

                message=(
                    "The source qualification contains "
                    "multiple connected requirements, "
                    "but only one was extracted. "
                    "Human review is required."
                ),
            )

            if notice not in issues:
                issues.append(notice)

            break

    if tuple(issues) == result.issues:
        return result

    return replace(
        result,
        issues=tuple(issues),
    )