import re

from dataclasses import dataclass, replace

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
    RequirementLevel,
)

from app.ai.job_description_verifier import (
    JobDescriptionVerificationResult,
    VerificationNotice,
    normalize_for_matching,
    claim_exists,
    verify_job_description_evidence,
)

from app.services.job_description_preprocessing import (
    PreparedJobDescription,
    SectionType,
    identify_heading,
)


JOB_REQUIREMENT_CLASSIFICATION_VERSION = "1.0"


# ==================================================
# 1. CLASSIFICATION CONFIGURATION
# ==================================================


REQUIRED_PATTERN = re.compile(
    r"\b(?:required|mandatory|must|essential)\b"
)

PREFERRED_PATTERN = re.compile(
    r"\b(?:preferred|optional|desirable|"
    r"nice to have|a plus)\b"
)

NOT_REQUIRED_PATTERN = re.compile(
    r"\bnot\s+(?:required|mandatory|essential)\b"
)

AMBIGUOUS_PATTERN = re.compile(
    r"\b(?:no|never|without|must not|"
    r"not preferred|not optional)\b"
)


NON_QUALIFICATION_SECTIONS = {
    "responsibilities",
    "benefits",
    "compensation",
    "about_company",
    "other",
}


REQUIREMENT_FIELDS = (
    "skill_requirements",
    "experience_requirements",
    "education_requirements",
    "certification_requirements",
    "other_qualifications",
)


# ==================================================
# 2. CLASSIFICATION DATA TYPES
# ==================================================


@dataclass(frozen=True)
class EvidenceContext:

    section_type: SectionType

    text: str


@dataclass(frozen=True)
class ClassificationDecision:

    level: RequirementLevel

    reason: str

    requires_review: bool = False


# ==================================================
# 3. LOCATE EVIDENCE IN SOURCE SECTIONS
# ==================================================


def find_evidence_contexts(
    evidence: str,
    prepared: PreparedJobDescription,
) -> tuple[EvidenceContext, ...]:
    """
    Locate evidence within actual section content.

    Return the surrounding source lines so that
    explicit wording outside a short evidence
    quotation is not automatically ignored.

    A section heading alone is not sufficient
    evidence for a qualification.
    """

    quote = normalize_for_matching(evidence)

    if not quote:
        return ()

    if identify_heading(evidence) is not None:
        return ()

    contexts = []

    seen = set()

    for section in prepared.sections:

        candidate = quote

        # Handle quotations containing both a
        # section heading and qualification text.

        if section.heading:

            heading = normalize_for_matching(
                section.heading
            )

            prefix = heading + " "

            if candidate.startswith(prefix):
                candidate = candidate[len(prefix):]

        if not candidate:
            continue

        # Normalize individual source lines while
        # preserving their positions in the section.

        lines = [
            normalize_for_matching(line)
            for line in section.text.splitlines()
            if line.strip()
        ]

        if not lines:
            continue

        spans = []

        cursor = 0

        for line in lines:

            start = cursor

            end = start + len(line)

            spans.append((start, end, line))

            cursor = end + 1

        searchable_text = " ".join(lines)

        # Use the same lexical boundaries as
        # the source evidence verifier.

        pattern = (
            r"(?<![\w+#.])"
            + re.escape(candidate)
            + r"(?![\w+#]|\.[\w])"
        )

        for match in re.finditer(
            pattern,
            searchable_text,
        ):

            matching_lines = [
                line
                for start, end, line in spans
                if (
                    start < match.end()
                    and end > match.start()
                )
            ]

            context_text = " ".join(
                matching_lines
            )

            key = (
                section.section_type,
                context_text,
            )

            if key in seen:
                continue

            seen.add(key)

            contexts.append(
                EvidenceContext(
                    section_type=section.section_type,
                    text=context_text,
                )
            )

    return tuple(contexts)


# ==================================================
# 4. CLASSIFY ONE SOURCE CONTEXT
# ==================================================


def classify_context(
    context: EvidenceContext,
) -> ClassificationDecision:

    text = normalize_for_matching(
        context.text
    )

    # Content outside qualification sections
    # requires separate semantic review.

    if (
        context.section_type
        in NON_QUALIFICATION_SECTIONS
    ):
        return ClassificationDecision(
            level="unspecified",
            reason="non_qualification_section",
            requires_review=True,
        )

    # Conservative handling of negation.

    if AMBIGUOUS_PATTERN.search(text):

        return ClassificationDecision(
            level="unspecified",
            reason="ambiguous_requirement_wording",
            requires_review=True,
        )

    explicitly_not_required = bool(
        NOT_REQUIRED_PATTERN.search(text)
    )

    # Remove "not required" before checking for
    # positive mandatory wording.

    positive_text = NOT_REQUIRED_PATTERN.sub(
        "",
        text,
    )

    explicitly_required = bool(
        REQUIRED_PATTERN.search(positive_text)
    )

    explicitly_preferred = bool(
        PREFERRED_PATTERN.search(positive_text)
    )

    # Do not guess when the source contains
    # conflicting requirement signals.

    if (
        explicitly_required
        and explicitly_preferred
    ) or (
        explicitly_required
        and explicitly_not_required
    ):
        return ClassificationDecision(
            level="unspecified",
            reason="conflicting_requirement_wording",
            requires_review=True,
        )

    # Explicit wording takes precedence over
    # a surrounding section heading.

    if explicitly_preferred:

        return ClassificationDecision(
            level="preferred",
            reason="explicit_preferred_wording",
        )

    if explicitly_required:

        return ClassificationDecision(
            level="required",
            reason="explicit_required_wording",
        )

    # "Not required" alone does not necessarily
    # establish that something is preferred.

    if explicitly_not_required:

        return ClassificationDecision(
            level="unspecified",
            reason="explicitly_not_required",
            requires_review=True,
        )

    # Otherwise use the deterministic
    # preprocessing section classification.

    if (
        context.section_type
        == "required_qualifications"
    ):
        return ClassificationDecision(
            level="required",
            reason="required_section_context",
        )

    if (
        context.section_type
        == "preferred_qualifications"
    ):
        return ClassificationDecision(
            level="preferred",
            reason="preferred_section_context",
        )

    return ClassificationDecision(
        level="unspecified",
        reason="no_explicit_requirement_level",
    )


# ==================================================
# 5. IDENTIFY REQUIREMENT CLAIMS
# ==================================================


def get_requirement_claims(
    record,
    field: str,
) -> list[str]:

    if field == "skill_requirements":

        return list(record.skills)

    if field == "certification_requirements":

        return [record.name]

    return [record.description]


# ==================================================
# 6. CLASSIFY A COMPLETE REQUIREMENT
# ==================================================


def classify_requirement(
    record,
    field: str,
    prepared: PreparedJobDescription,
) -> ClassificationDecision:

    claims = get_requirement_claims(
        record,
        field,
    )

    relevant_evidence = []

    for quote in record.evidence:

        # Ignore standalone headings.

        if identify_heading(quote) is not None:
            continue

        # Only use quotations that support
        # at least one of the actual claims.

        if any(
            claim_exists(claim, quote)
            for claim in claims
        ):
            relevant_evidence.append(quote)

    if not relevant_evidence:

        return ClassificationDecision(
            level="unspecified",
            reason="missing_classification_context",
            requires_review=True,
        )

    contexts = []

    for quote in relevant_evidence:

        found = find_evidence_contexts(
            quote,
            prepared,
        )

        if not found:

            return ClassificationDecision(
                level="unspecified",
                reason="evidence_context_not_found",
                requires_review=True,
            )

        contexts.extend(found)

    decisions = [
        classify_context(context)
        for context in contexts
    ]

    # Preserve uncertainty when any supporting
    # context requires human review.

    for decision in decisions:

        if decision.requires_review:

            return decision

    levels = {
        decision.level
        for decision in decisions
    }

    # Evidence appearing in conflicting sections
    # must not be assigned an arbitrary priority.

    if len(levels) != 1:

        return ClassificationDecision(
            level="unspecified",
            reason="conflicting_section_context",
            requires_review=True,
        )

    return decisions[0]


# ==================================================
# 7. APPLY CLASSIFICATION TO VERIFIED PROFILE
# ==================================================


def verify_requirement_classifications(
    profile: JobDescriptionProfile,
    prepared: PreparedJobDescription,
) -> JobDescriptionVerificationResult:
    """
    Run source verification first, then validate
    the required/preferred classifications.

    Preserve the original AI-generated profile.

    Matching eligibility remains disabled until
    all semantic and security checks are ready.
    """

    source_result = (
        verify_job_description_evidence(
            profile,
            prepared.normalized_text,
        )
    )

    filtered = source_result.profile.model_dump()

    issues = list(source_result.issues)

    repairs = list(source_result.repairs)

    for field in REQUIREMENT_FIELDS:

        records = getattr(
            source_result.profile,
            field,
        )

        updated_records = []

        for index, record in enumerate(records):

            # Indices refer to the source-verified
            # profile, not the original raw profile.

            path = (
                f"source_verified.{field}"
                f"[{index}].level"
            )

            decision = classify_requirement(
                record=record,
                field=field,
                prepared=prepared,
            )

            data = record.model_dump()

            if decision.requires_review:

                issues.append(
                    VerificationNotice(
                        path=path,
                        code=decision.reason,
                        message=(
                            "Requirement classification "
                            "could not be safely established."
                        ),
                    )
                )

            if record.level != decision.level:

                data["level"] = decision.level

                repairs.append(
                    VerificationNotice(
                        path=path,
                        code="requirement_level_corrected",
                        message=(
                            f"Changed requirement level "
                            f"from '{record.level}' "
                            f"to '{decision.level}'. "
                            f"Reason: {decision.reason}."
                        ),
                    )
                )

            validated = type(record).model_validate(
                data
            )

            updated_records.append(
                validated.model_dump()
            )

        filtered[field] = updated_records

    verified_profile = (
        JobDescriptionProfile.model_validate(
            filtered
        )
    )

    return replace(
        source_result,
        profile=verified_profile,
        issues=tuple(issues),
        repairs=tuple(repairs),
    )