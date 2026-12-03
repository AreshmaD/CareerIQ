import re
import unicodedata

from dataclasses import dataclass
from typing import Literal

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
    SourcedText,
    EvidenceRecord,
)


JOB_DESCRIPTION_VERIFICATION_VERSION = "1.0"


# ==================================================
# 1. VERIFICATION DATA TYPES
# ==================================================


@dataclass(frozen=True)
class VerificationNotice:
    path: str
    code: str
    message: str


@dataclass(frozen=True)
class JobDescriptionVerificationResult:
    profile: JobDescriptionProfile
    checked_items: int
    retained_items: int
    issues: tuple[VerificationNotice, ...]
    repairs: tuple[VerificationNotice, ...] = ()

    @property
    def status(self) -> Literal[
        "ok", "review_required"
    ]:
        return (
            "review_required"
            if self.issues
            else "ok"
        )

    @property
    def excluded_items(self) -> int:

        return (
            self.checked_items
            - self.retained_items
        )

    @property
    def retention_rate(self) -> float:

        if not self.checked_items:
            return 0.0

        return round(
            self.retained_items
            / self.checked_items,
            4,
        )

    @property
    def eligible_for_matching(self) -> bool:

        # Source verification alone is insufficient.
        # Enable matching only after semantic and
        # security verification are implemented.

        return False


# ==================================================
# 2. TEXT NORMALIZATION
# ==================================================


def normalize_for_matching(text: str) -> str:

    normalized = unicodedata.normalize(
        "NFC",
        text,
    )

    return " ".join(
        normalized.casefold().split()
    )


# ==================================================
# 3. BOUNDARY-AWARE TEXT MATCHING
# ==================================================


def claim_exists(
    value: str,
    source_text: str,
) -> bool:

    claim = normalize_for_matching(value)

    source = normalize_for_matching(
        source_text
    )

    if not claim or not source:
        return False

    pattern = (
        r"(?<![\w+#.])"
        + re.escape(claim)
        + r"(?![\w+#]|\.[\w])"
    )

    return re.search(
        pattern,
        source,
    ) is not None


# ==================================================
# 4. SAFE QUOTATION NORMALIZATION
# ==================================================


def unwrap_quotes(text: str) -> str:

    text = text.strip()

    quote_pairs = (
        ('"', '"'),
        ("“", "”"),
        ("‘", "’"),
        ("'", "'"),
    )

    for opening, closing in quote_pairs:

        if (
            len(text) >= 2
            and text.startswith(opening)
            and text.endswith(closing)
        ):
            return text[1:-1].strip()

    return text


def resolve_supported_text(
    value: str,
    sources: list[str],
) -> str | None:

    # First preserve the original value when it
    # already appears in a supporting source.

    if any(
        claim_exists(value, source)
        for source in sources
    ):
        return value

    # Remove one pair of surrounding quotation
    # marks only if the result is source-supported.

    unwrapped = unwrap_quotes(value)

    if (
        unwrapped != value
        and unwrapped
        and any(
            claim_exists(unwrapped, source)
            for source in sources
        )
    ):
        return unwrapped

    return None


def evidence_exists(
    evidence: str,
    source_text: str,
) -> bool:

    return resolve_supported_text(
        evidence,
        [source_text],
    ) is not None


# ==================================================
# 5. REUSABLE TEXT VERIFICATION
# ==================================================


def verify_text(
    value: str,
    sources: list[str],
    path: str,
    error_code: str,
    issues: list[VerificationNotice],
    repairs: list[VerificationNotice],
) -> str | None:

    resolved = resolve_supported_text(
        value,
        sources,
    )

    if resolved is None:

        message = (
            "Evidence quotation was not found "
            "in the source job description."
            if error_code == "evidence_not_found"
            else
            "Extracted claim was not found "
            "in its supporting evidence."
        )

        issues.append(
            VerificationNotice(
                path=path,
                code=error_code,
                message=message,
            )
        )

        return None

    if resolved != value:

        repairs.append(
            VerificationNotice(
                path=path,
                code="quotation_normalized",
                message=(
                    "Removed unnecessary surrounding "
                    "quotation marks after confirming "
                    "source support."
                ),
            )
        )

    return resolved


# ==================================================
# 6. VERIFY INDIVIDUAL SOURCED FIELDS
# ==================================================


def verify_sourced_item(
    item: SourcedText,
    source_text: str,
    path: str,
) -> tuple[
    dict | None,
    list[VerificationNotice],
    list[VerificationNotice],
]:

    issues = []
    repairs = []

    evidence = verify_text(
        value=item.evidence,
        sources=[source_text],
        path=f"{path}.evidence",
        error_code="evidence_not_found",
        issues=issues,
        repairs=repairs,
    )

    if evidence is None:
        return None, issues, []

    value = verify_text(
        value=item.value,
        sources=[evidence],
        path=f"{path}.value",
        error_code="claim_not_supported",
        issues=issues,
        repairs=repairs,
    )

    if value is None:
        return None, issues, []

    return {
        "value": value,
        "evidence": evidence,
    }, issues, repairs


# ==================================================
# 7. VERIFY GROUPED REQUIREMENTS
# ==================================================


GROUPED_TEXT_FIELDS = {
    "skill_requirements": (
        "skills",
    ),
    "experience_requirements": (
        "description",
    ),
    "education_requirements": (
        "description",
        "degree",
        "field_of_study",
    ),
    "certification_requirements": (
        "name",
        "issuer",
    ),
    "other_qualifications": (
        "description",
    ),
}


def verify_grouped_requirement(
    record: EvidenceRecord,
    source_text: str,
    path: str,
    text_fields: tuple[str, ...],
) -> tuple[
    dict | None,
    list[VerificationNotice],
    list[VerificationNotice],
]:

    issues = []
    repairs = []

    data = record.model_dump()

    verified_evidence = []

    # Validate every supporting quotation.

    for index, quote in enumerate(
        record.evidence
    ):

        resolved = verify_text(
            value=quote,
            sources=[source_text],
            path=f"{path}.evidence[{index}]",
            error_code="evidence_not_found",
            issues=issues,
            repairs=repairs,
        )

        if resolved is not None:
            verified_evidence.append(resolved)

    # Do not accept a requirement containing
    # unsupported original evidence.

    if issues:
        return None, issues, []

    data["evidence"] = verified_evidence

    # Verify the textual claims against the
    # confirmed supporting evidence.

    for field in text_fields:

        value = data[field]

        if value is None:
            continue

        if isinstance(value, list):

            verified_values = []

            for index, entry in enumerate(value):

                resolved = verify_text(
                    value=entry,
                    sources=verified_evidence,
                    path=f"{path}.{field}[{index}]",
                    error_code="claim_not_supported",
                    issues=issues,
                    repairs=repairs,
                )

                if resolved is not None:
                    verified_values.append(
                        resolved
                    )

            data[field] = verified_values

        else:

            resolved = verify_text(
                value=value,
                sources=verified_evidence,
                path=f"{path}.{field}",
                error_code="claim_not_supported",
                issues=issues,
                repairs=repairs,
            )

            if resolved is not None:
                data[field] = resolved

    if issues:
        return None, issues, []

    return data, issues, repairs


# ==================================================
# 8. MAIN SOURCE VERIFICATION PIPELINE
# ==================================================


def verify_job_description_evidence(
    profile: JobDescriptionProfile,
    source_text: str,
) -> JobDescriptionVerificationResult:

    if not source_text.strip():
        raise ValueError(
            "Source job description cannot be empty."
        )

    filtered = profile.model_dump()

    issues = []

    repairs = []

    checked_items = 0

    retained_items = 0

    # ----------------------------------------------
    # Verify individual metadata fields.
    # ----------------------------------------------

    for field in (
        "job_title",
        "company",
        "location",
        "employment_type",
        "work_arrangement",
        "summary",
    ):

        item = getattr(profile, field)

        if item is None:
            continue

        checked_items += 1

        accepted, failures, corrections = (
            verify_sourced_item(
                item,
                source_text,
                field,
            )
        )

        issues.extend(failures)

        filtered[field] = accepted

        if accepted is not None:

            retained_items += 1

            repairs.extend(corrections)

    # ----------------------------------------------
    # Verify job responsibilities.
    # ----------------------------------------------

    accepted_responsibilities = []

    for index, item in enumerate(
        profile.responsibilities
    ):

        checked_items += 1

        accepted, failures, corrections = (
            verify_sourced_item(
                item,
                source_text,
                f"responsibilities[{index}]",
            )
        )

        issues.extend(failures)

        if accepted is not None:

            accepted_responsibilities.append(
                accepted
            )

            retained_items += 1

            repairs.extend(corrections)

    filtered["responsibilities"] = (
        accepted_responsibilities
    )

    # ----------------------------------------------
    # Verify grouped qualifications.
    # ----------------------------------------------

    for field, text_fields in (
        GROUPED_TEXT_FIELDS.items()
    ):

        accepted_requirements = []

        for index, record in enumerate(
            getattr(profile, field)
        ):

            checked_items += 1

            accepted, failures, corrections = (
                verify_grouped_requirement(
                    record=record,
                    source_text=source_text,
                    path=f"{field}[{index}]",
                    text_fields=text_fields,
                )
            )

            issues.extend(failures)

            if accepted is not None:

                # Revalidate repaired records before
                # accepting them into the profile.

                validated = type(record).model_validate(
                    accepted
                )

                accepted_requirements.append(
                    validated.model_dump()
                )

                retained_items += 1

                repairs.extend(corrections)

        filtered[field] = accepted_requirements

    # ----------------------------------------------
    # Reject profiles without supported content.
    # ----------------------------------------------

    if retained_items == 0:

        issues.append(
            VerificationNotice(
                path="profile",
                code="no_supported_content",
                message=(
                    "The profile contains no "
                    "source-supported information."
                ),
            )
        )

    verified_profile = (
        JobDescriptionProfile.model_validate(
            filtered
        )
    )

    return JobDescriptionVerificationResult(
        profile=verified_profile,
        checked_items=checked_items,
        retained_items=retained_items,
        issues=tuple(issues),
        repairs=tuple(repairs),
    )