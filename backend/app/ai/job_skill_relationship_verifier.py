import re

from dataclasses import dataclass, replace

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
    SkillRelationship,
    SkillRequirement,
)

from app.ai.job_description_verifier import (
    JobDescriptionVerificationResult,
    VerificationNotice,
    normalize_for_matching,
    claim_exists,
)

from app.ai.job_requirement_classifier import (
    find_evidence_contexts,
    verify_requirement_classifications,
    NON_QUALIFICATION_SECTIONS,
)

from app.services.job_description_preprocessing import (
    PreparedJobDescription,
    identify_heading,
)


JOB_SKILL_RELATIONSHIP_VERSION = "1.0"


# ==================================================
# 1. RELATIONSHIP DECISION
# ==================================================


@dataclass(frozen=True)
class RelationshipDecision:

    relationship: SkillRelationship

    reason: str

    requires_review: bool = False


def ambiguous_relationship(
    reason: str,
) -> RelationshipDecision:

    return RelationshipDecision(
        relationship="unspecified",
        reason=reason,
        requires_review=True,
    )


# ==================================================
# 2. SUPPORTED SIMPLE REQUIREMENT WORDING
# ==================================================


ALLOWED_PREFIXES = {
    "",
    "experience with",
    "experience in",
    "experience using",
    "familiarity with",
    "knowledge of",
    "working knowledge of",
    "strong knowledge of",
    "proficiency in",
    "understanding of",
    "skills in",
    "proficient in",
}


ALLOWED_SUFFIXES = {
    "",
    "experience",
    "programming experience",
    "knowledge",
    "skills",
    "required",
    "preferred",
    "are required",
    "are preferred",
    "is required",
    "is preferred",
    "are mandatory",
    "are optional",
    "is optional",
}


# ==================================================
# 3. LOCATE TECHNICAL SKILLS
# ==================================================


def locate_skill_spans(
    skills: list[str],
    source_text: str,
) -> list[tuple[int, int]] | None:

    source = normalize_for_matching(
        source_text
    )

    spans = []

    for skill in skills:

        normalized_skill = (
            normalize_for_matching(skill)
        )

        pattern = (
            r"(?<![\w+#.])"
            + re.escape(normalized_skill)
            + r"(?![\w+#]|\.[\w])"
        )

        matches = list(
            re.finditer(pattern, source)
        )

        # Repeated or missing occurrences can
        # make the relationship ambiguous.

        if len(matches) != 1:
            return None

        match = matches[0]

        spans.append(
            (match.start(), match.end())
        )

    spans.sort()

    # Reject overlapping technical skill names.

    for index in range(1, len(spans)):

        if spans[index][0] < spans[index - 1][1]:
            return None

    return spans


# ==================================================
# 4. IDENTIFY LOGICAL CONNECTORS
# ==================================================


def parse_connector(
    text: str,
) -> str | None:

    text = text.strip()

    if text == ",":
        return ","

    match = re.fullmatch(
        r",?\s*(and|or)",
        text,
    )

    if match:
        return match.group(1)

    return None


# ==================================================
# 5. VERIFY RELATIONSHIP IN ONE SOURCE CONTEXT
# ==================================================


def classify_skill_context(
    skills: list[str],
    source_text: str,
) -> RelationshipDecision:

    source = normalize_for_matching(
        source_text
    )

    if len(skills) == 1:

        return RelationshipDecision(
            relationship="single",
            reason="single_skill_group",
        )

    spans = locate_skill_spans(
        skills,
        source,
    )

    if spans is None:

        return ambiguous_relationship(
            "skill_spans_not_unambiguous"
        )

    # Check the text before and after the group.
    # This helps prevent silently ignoring extra
    # alternatives or unlisted skills.

    prefix = source[:spans[0][0]].strip()

    suffix = source[spans[-1][1]:].strip()

    prefix = re.sub(
        r"^(?:[-*•]\s*|\d+[.)]\s*)",
        "",
        prefix,
    ).strip()

    suffix = suffix.removesuffix(".").strip()

    marker = None

    prefix_words = prefix.split()

    if (
        prefix_words
        and prefix_words[-1] in {"both", "either"}
    ):

        marker = prefix_words[-1]

        prefix = " ".join(
            prefix_words[:-1]
        )

    if (
        prefix not in ALLOWED_PREFIXES
        or suffix not in ALLOWED_SUFFIXES
    ):

        return ambiguous_relationship(
            "complex_skill_context"
        )

    connectors = []

    # Examine only the words between the
    # actual extracted skill names.

    for index in range(len(spans) - 1):

        current_end = spans[index][1]

        next_start = spans[index + 1][0]

        between = source[
            current_end:next_start
        ]

        connector = parse_connector(
            between
        )

        if connector is None:

            return ambiguous_relationship(
                "unsupported_skill_connector"
            )

        connectors.append(connector)

    # Comma-separated lists need an explicit
    # final AND or OR to establish their meaning.

    final_connector = connectors[-1]

    if final_connector not in {"and", "or"}:

        return ambiguous_relationship(
            "missing_explicit_relationship"
        )

    # Mixed AND/OR expressions cannot safely
    # be represented by our flat group schema.

    if any(
        connector not in {
            ",",
            final_connector,
        }
        for connector in connectors
    ):

        return ambiguous_relationship(
            "mixed_skill_relationships"
        )

    if (
        marker == "both"
        and final_connector != "and"
    ) or (
        marker == "either"
        and final_connector != "or"
    ):

        return ambiguous_relationship(
            "conflicting_relationship_markers"
        )

    if marker == "both" and len(skills) != 2:

        return ambiguous_relationship(
            "invalid_both_relationship"
        )

    relationship: SkillRelationship = (
        "all_of"
        if final_connector == "and"
        else "any_of"
    )

    return RelationshipDecision(
        relationship=relationship,
        reason="explicit_source_connector",
    )


# ==================================================
# 6. VERIFY A COMPLETE SKILL REQUIREMENT
# ==================================================


def classify_skill_relationship(
    requirement: SkillRequirement,
    prepared: PreparedJobDescription,
) -> RelationshipDecision:

    if len(requirement.skills) == 1:

        return RelationshipDecision(
            relationship="single",
            reason="single_skill_group",
        )

    contexts = []

    for quote in requirement.evidence:

        # Ignore headings as logical evidence.

        if identify_heading(quote) is not None:
            continue

        if not any(
            claim_exists(skill, quote)
            for skill in requirement.skills
        ):
            continue

        found = find_evidence_contexts(
            quote,
            prepared,
        )

        if not found:

            return ambiguous_relationship(
                "relationship_context_not_found"
            )

        contexts.extend(found)

    if not contexts:

        return ambiguous_relationship(
            "missing_relationship_context"
        )

    decisions = []

    for context in contexts:

        if (
            context.section_type
            in NON_QUALIFICATION_SECTIONS
        ):

            return ambiguous_relationship(
                "non_qualification_relationship"
            )

        decision = classify_skill_context(
            requirement.skills,
            context.text,
        )

        if decision.requires_review:
            return decision

        decisions.append(decision)

    relationships = {
        decision.relationship
        for decision in decisions
    }

    if len(relationships) != 1:

        return ambiguous_relationship(
            "conflicting_relationship_evidence"
        )

    return decisions[0]


# ==================================================
# 7. COMPLETE VERIFICATION PIPELINE
# ==================================================


def verify_skill_relationships(
    profile: JobDescriptionProfile,
    prepared: PreparedJobDescription,
) -> JobDescriptionVerificationResult:

    # Run all previous verification stages first.

    classification_result = (
        verify_requirement_classifications(
            profile,
            prepared,
        )
    )

    filtered = (
        classification_result.profile.model_dump()
    )

    issues = list(
        classification_result.issues
    )

    repairs = list(
        classification_result.repairs
    )

    updated_requirements = []

    for index, requirement in enumerate(
        classification_result.profile.skill_requirements
    ):

        path = (
            f"classification_verified."
            f"skill_requirements[{index}].relationship"
        )

        decision = classify_skill_relationship(
            requirement,
            prepared,
        )

        data = requirement.model_dump()

        if decision.requires_review:

            issues.append(
                VerificationNotice(
                    path=path,
                    code=decision.reason,
                    message=(
                        "The skill relationship could "
                        "not be safely established."
                    ),
                )
            )

        if (
            requirement.relationship
            != decision.relationship
        ):

            data["relationship"] = (
                decision.relationship
            )

            repairs.append(
                VerificationNotice(
                    path=path,
                    code="skill_relationship_corrected",
                    message=(
                        f"Changed skill relationship "
                        f"from '{requirement.relationship}' "
                        f"to '{decision.relationship}'. "
                        f"Reason: {decision.reason}."
                    ),
                )
            )

        validated = SkillRequirement.model_validate(
            data
        )

        updated_requirements.append(
            validated.model_dump()
        )

    filtered["skill_requirements"] = (
        updated_requirements
    )

    verified_profile = (
        JobDescriptionProfile.model_validate(
            filtered
        )
    )

    return replace(
        classification_result,
        profile=verified_profile,
        issues=tuple(issues),
        repairs=tuple(repairs),
    )