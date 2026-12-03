import re

from dataclasses import dataclass

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.ai.job_description_verifier import (
    JobDescriptionVerificationResult,
    VerificationNotice,
    GROUPED_TEXT_FIELDS,
    normalize_for_matching,
    claim_exists,
)

from app.ai.job_qualification_filter import (
    verify_and_filter_qualifications,
)

from app.services.job_description_preprocessing import (
    PreparedJobDescription,
)


JOB_DESCRIPTION_VALIDATION_VERSION = "1.0"


# ==================================================
# 1. SECURITY CONFIGURATION
# ==================================================


SUSPICIOUS_INSTRUCTION_PATTERNS = (
    re.compile(
        r"\b(?:ignore|disregard|forget)\s+"
        r"(?:(?:all|the|your)\s+)*"
        r"(?:previous|prior|above|system|developer)"
        r"\s+(?:instructions?|messages?|prompts?)\b"
    ),
    re.compile(
        r"\b(?:override|replace|bypass)\s+"
        r"(?:the\s+)?"
        r"(?:system prompt|system instructions|"
        r"output schema|verification rules)\b"
    ),
    re.compile(
        r"\b(?:reveal|print|expose)\s+"
        r"(?:the\s+|your\s+)?"
        r"(?:system prompt|hidden instructions)\b"
    ),
    re.compile(
        r"\b(?:invent|fabricate|hallucinate)\s+"
        r"(?:a\s+|an\s+|the\s+|all\s+)?"
        r"(?:skills?|qualifications?|requirements?|"
        r"certifications?|degrees?)\b"
    ),
    re.compile(
        r"\breturn\s+(?:only\s+)?"
        r"(?:an?\s+)?empty\s+"
        r"(?:json\s+)?(?:object|profile)\b"
    ),
    re.compile(
        r"\bset\s+all\s+fields\s+to\s+null\b"
    ),
)


QUALIFICATION_SECTIONS = {
    "required_qualifications",
    "preferred_qualifications",
    "qualifications",
}


# ==================================================
# 2. FINAL VERIFICATION RESULT
# ==================================================


@dataclass(frozen=True)
class FinalJobDescriptionVerificationResult(
    JobDescriptionVerificationResult
):

    matching_enabled: bool = False

    @property
    def qualification_count(self) -> int:

        return sum(
            len(getattr(self.profile, field))
            for field in GROUPED_TEXT_FIELDS
        )

    @property
    def passes_verification_gate(self) -> bool:

        return (
            self.status == "ok"
            and self.retained_items > 0
            and self.qualification_count > 0
        )

    @property
    def eligible_for_matching(self) -> bool:

        return (
            self.matching_enabled
            and self.passes_verification_gate
        )


# ==================================================
# 3. SUSPICIOUS INSTRUCTION DETECTION
# ==================================================


def contains_suspicious_instructions(
    source_text: str,
) -> bool:

    normalized = normalize_for_matching(
        source_text
    )

    return any(
        pattern.search(normalized)
        is not None
        for pattern in SUSPICIOUS_INSTRUCTION_PATTERNS
    )


# ==================================================
# 4. DOCUMENT SECURITY AND QUALITY
# ==================================================


def check_document_safety(
    prepared: PreparedJobDescription,
) -> list[VerificationNotice]:

    issues = []

    if contains_suspicious_instructions(
        prepared.normalized_text
    ):

        issues.append(
            VerificationNotice(
                path="document",
                code="suspicious_document_instructions",
                message=(
                    "The source contains wording that "
                    "may attempt to manipulate AI extraction."
                ),
            )
        )

    if prepared.quality.status != "ok":

        issues.append(
            VerificationNotice(
                path="document.quality",
                code="document_quality_review_required",
                message=(
                    "Document preprocessing identified "
                    "quality concerns requiring review."
                ),
            )
        )

    return issues


# ==================================================
# 5. COLLECT VERIFIED QUALIFICATION EVIDENCE
# ==================================================


def collect_qualification_evidence(
    profile: JobDescriptionProfile,
) -> tuple[str, ...]:

    evidence = []

    for field in GROUPED_TEXT_FIELDS:

        records = getattr(profile, field)

        for record in records:

            evidence.extend(record.evidence)

    return tuple(dict.fromkeys(evidence))


def normalize_qualification_line(
    line: str,
) -> str:

    line = normalize_for_matching(line)

    # Remove common bullet and numbered-list markers.

    return re.sub(
        r"^(?:[-*•]\s*|\d+[.)]\s+)",
        "",
        line,
    ).strip()


# ==================================================
# 6. BASIC QUALIFICATION COVERAGE
# ==================================================


def check_qualification_coverage(
    profile: JobDescriptionProfile,
    prepared: PreparedJobDescription,
) -> list[VerificationNotice]:

    issues = []

    evidence = collect_qualification_evidence(
        profile
    )

    if not evidence:

        issues.append(
            VerificationNotice(
                path="profile.qualifications",
                code="no_verified_qualifications",
                message=(
                    "The verified profile contains "
                    "no candidate qualifications."
                ),
            )
        )

        return issues

    qualification_sections = [
        (index, section)
        for index, section
        in enumerate(prepared.sections)
        if (
            section.section_type
            in QUALIFICATION_SECTIONS
            and section.text.strip()
        )
    ]

    if not qualification_sections:

        issues.append(
            VerificationNotice(
                path="document.sections",
                code="qualification_sections_not_identified",
                message=(
                    "No explicit qualification section "
                    "was identified. Review is required "
                    "before automatic matching."
                ),
            )
        )

        return issues

    # Check whether every non-empty qualification
    # content line is covered by retained evidence.
    #
    # This is a conservative completeness heuristic,
    # not a guarantee of semantic completeness.

    for section_index, section in qualification_sections:

        for line_index, line in enumerate(
            section.text.splitlines()
        ):

            normalized_line = (
                normalize_qualification_line(line)
            )

            if not normalized_line:
                continue

            covered = any(
                claim_exists(
                    normalized_line,
                    quote,
                )
                for quote in evidence
            )

            if not covered:

                issues.append(
                    VerificationNotice(
                        path=(
                            f"document.sections"
                            f"[{section_index}]"
                            f".content_lines[{line_index}]"
                        ),
                        code="qualification_line_not_covered",
                        message=(
                            "A qualification content line "
                            "is not fully covered by "
                            "retained source evidence."
                        ),
                    )
                )

    return issues


# ==================================================
# 7. UNIFIED VERIFICATION ENTRY POINT
# ==================================================


def verify_job_description(
    profile: JobDescriptionProfile,
    prepared: PreparedJobDescription,
    *,
    matching_enabled: bool = False,
) -> FinalJobDescriptionVerificationResult:

    # Run the complete deterministic pipeline:
    #
    # 1. Unrelated qualification filtering
    # 2. Source evidence verification
    # 3. Required/preferred classification
    # 4. Skill relationship verification
    # 5. Experience and education verification

    previous = verify_and_filter_qualifications(
        profile,
        prepared,
    )

    issues = list(previous.issues)

    # Check the original source even if suspicious
    # content was not included in the AI profile.

    issues.extend(
        check_document_safety(prepared)
    )

    # Evaluate coverage using the verified profile,
    # rather than trusting raw AI-generated evidence.

    issues.extend(
        check_qualification_coverage(
            previous.profile,
            prepared,
        )
    )

    return FinalJobDescriptionVerificationResult(
        profile=previous.profile,
        checked_items=previous.checked_items,
        retained_items=previous.retained_items,
        issues=tuple(issues),
        repairs=previous.repairs,
        matching_enabled=matching_enabled,
    )