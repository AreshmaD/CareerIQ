import re
import unicodedata

from dataclasses import dataclass
from typing import Literal

from pydantic import ValidationError

from app.ai.ollama_client import OllamaClient

from app.ai.resume_parser import parse_resume

from app.ai.resume_schemas import (
    ResumeProfile,
    SourcedText,
)
from app.ai.resume_grounding import (
    GroundingRepair,
    repair_project_record,
)


VERIFICATION_VERSION = "1.4"


@dataclass(frozen=True)
class VerificationIssue:
    path: str
    code: str
    message: str


@dataclass(frozen=True)
class VerificationResult:
    profile: ResumeProfile
    checked_items: int
    retained_items: int
    issues: tuple[VerificationIssue, ...]
    repairs: tuple[GroundingRepair, ...] = ()

    @property
    def status(self) -> Literal[
        "ok",
        "review_required",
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
        return (
            self.status == "ok"
            and self.retained_items > 0
        )

def normalize_for_matching(text: str) -> str:
    text = unicodedata.normalize(
        "NFC",
        text,
    )

    return " ".join(
        text.casefold().split()
    )


def evidence_exists(
    evidence: str,
    source_text: str,
) -> bool:

    quote = normalize_for_matching(evidence)

    source = normalize_for_matching(source_text)

    if not quote:
        return False

    # First, attempt the original exact match.
    if quote in source:
        return True

    # Handle quotation wrappers added by the LLM.
    quote_pairs = (
        ('"', '"'),
        ('“', '”'),
    )

    for opening, closing in quote_pairs:

        if (
            len(quote) >= 2
            and quote.startswith(opening)
            and quote.endswith(closing)
        ):
            unwrapped = quote[1:-1].strip()

            if unwrapped and unwrapped in source:
                return True

    return False

def claim_exists(
    value: str,
    evidence: str,
) -> bool:

    claim = normalize_for_matching(value)

    quote = normalize_for_matching(evidence)

    if not claim:
        return False

    pattern = (
        r"(?<![\w+#.])"
        + re.escape(claim)
        + r"(?![\w+#])"
    )

    return re.search(
        pattern,
        quote,
    ) is not None

def verify_sourced_value(
    item: SourcedText,
    source_text: str,
    path: str,
) -> list[VerificationIssue]:

    if not evidence_exists(
        item.evidence,
        source_text,
    ):
        return [
            VerificationIssue(
                path=path,
                code="evidence_not_found",
                message=(
                    "Evidence quotation was not "
                    "found in the source resume."
                ),
            )
        ]

    if not claim_exists(
        item.value,
        item.evidence,
    ):
        return [
            VerificationIssue(
                path=path,
                code="claim_not_supported",
                message=(
                    "Extracted value was not found "
                    "in its supporting evidence."
                ),
            )
        ]

    return []


def verify_grouped_record(
    record,
    source_text: str,
    path: str,
) -> list[VerificationIssue]:

    issues = []

    for index, quote in enumerate(
        record.evidence
    ):
        if not evidence_exists(
            quote,
            source_text,
        ):
            issues.append(
                VerificationIssue(
                    path=f"{path}.evidence[{index}]",
                    code="evidence_not_found",
                    message=(
                        "Record evidence was not "
                        "found in the source resume."
                    ),
                )
            )

    if issues:
        return issues

    fields = record.model_dump(
        exclude={"evidence"}
    )

    for field, value in fields.items():

        if value is None:
            continue

        values = (
            value
            if isinstance(value, list)
            else [value]
        )

        for index, claim in enumerate(values):

            supported = any(
                claim_exists(claim, quote)
                for quote in record.evidence
            )

            if supported:
                continue

            field_path = f"{path}.{field}"

            if isinstance(value, list):
                field_path += f"[{index}]"

            issues.append(
                VerificationIssue(
                    path=field_path,
                    code="claim_not_supported",
                    message=(
                        "Record field was not found "
                        "in its supporting evidence."
                    ),
                )
            )

    return issues


def retain_supported_work_experience(
    record,
    source_text: str,
    path: str,
    failures: list[VerificationIssue],
):
    """
    Retain a work experience record only when
    its verification failures are limited to
    unsupported highlights.

    Original verification issues remain active.
    """

    if not failures:
        return None

    data = record.model_dump()

    highlights = data.get("highlights")

    if not isinstance(highlights, list):
        return None

    highlight_paths = {
        f"{path}.highlights[{index}]": index
        for index in range(len(highlights))
    }

    excluded_indices = set()

    for failure in failures:

        if failure.code != "claim_not_supported":
            return None

        if failure.path not in highlight_paths:
            return None

        excluded_indices.add(
            highlight_paths[failure.path]
        )

    data["highlights"] = [
        highlight
        for index, highlight in enumerate(highlights)
        if index not in excluded_indices
    ]

    # Do not preserve an empty employment record.

    if not any(
        isinstance(value, str) and value.strip()
        for field, value in data.items()
        if field not in {"evidence", "highlights"}
    ):
        return None

    # Validate the cleaned record against the schema.

    try:

        cleaned = type(record).model_validate(data)

    except ValidationError:

        return None

    # Recheck every remaining field and evidence quote.

    remaining_failures = verify_grouped_record(
        cleaned,
        source_text,
        path,
    )

    if remaining_failures:
        return None

    return cleaned


SUSPICIOUS_PATTERNS = (
    r"\bignore\s+(?:all\s+)?"
    r"(?:previous|prior|system|above)"
    r"\s+instructions\b",

    r"\boverride\s+(?:the\s+)?"
    r"system\s+prompt\b",

    r"\b(?:invent|fabricate)\s+"
    r"(?:a\s+|an\s+)?"
    r"(?:skill|certification|degree|employer)\b",
)


def contains_suspicious_instructions(
    source_text: str,
) -> bool:

    normalized = normalize_for_matching(
        source_text
    )

    return any(
        re.search(pattern, normalized)
        is not None
        for pattern in SUSPICIOUS_PATTERNS
    )


def verify_resume_profile(
    profile: ResumeProfile,
    source_text: str,
) -> VerificationResult:

    if not source_text.strip():
        raise ValueError(
            "Source resume text cannot be empty."
        )

    filtered = profile.model_dump()

    issues = []

    repairs = []

    checked_items = 0
    retained_items = 0

    # 1. Check suspicious document instructions.

    if contains_suspicious_instructions(
        source_text
    ):
        issues.append(
            VerificationIssue(
                path="document",
                code="suspicious_instructions",
                message=(
                    "Potential prompt injection "
                    "requires human review."
                ),
            )
        )

    # 2. Verify contact information.

    for field in type(
        profile.contact
    ).model_fields:

        item = getattr(
            profile.contact,
            field,
        )

        if item is None:
            continue

        checked_items += 1

        failures = verify_sourced_value(
            item,
            source_text,
            f"contact.{field}",
        )

        if failures:
            issues.extend(failures)

            filtered["contact"][field] = None

        else:
            retained_items += 1

    # 3. Verify headline and summary.

    for field in ("headline", "summary"):

        item = getattr(profile, field)

        if item is None:
            continue

        checked_items += 1

        failures = verify_sourced_value(
            item,
            source_text,
            field,
        )

        if failures:
            issues.extend(failures)

            filtered[field] = None

        else:
            retained_items += 1

    # 4. Verify and deduplicate sourced lists.

    for field in ("skills", "languages"):

        accepted = []

        seen = set()

        for index, item in enumerate(
            getattr(profile, field)
        ):
            checked_items += 1

            path = f"{field}[{index}]"

            failures = verify_sourced_value(
                item,
                source_text,
                path,
            )

            if failures:
                issues.extend(failures)

                continue

            key = normalize_for_matching(
                item.value
            )

            if key in seen:
                issues.append(
                    VerificationIssue(
                        path=path,
                        code="duplicate_claim",
                        message=(
                            "Duplicate extracted "
                            "value was excluded."
                        ),
                    )
                )

                continue

            seen.add(key)

            accepted.append(
                item.model_dump()
            )

            retained_items += 1

        filtered[field] = accepted 

    # 5. Verify grouped professional records.

    verified_skills = {
        item["value"]
        for item in filtered["skills"]
    }

    for field in (
        "work_experience",
        "education",
        "projects",
        "certifications",
    ):
        accepted = []

        for index, record in enumerate(
            getattr(profile, field)
        ):
            checked_items += 1

            path = f"{field}[{index}]"

            record_repairs = ()

            if field == "projects":

                record, record_repairs = (
                    repair_project_record(
                        project=record,
                        source_text=source_text,
                        verified_skills=verified_skills,
                        path=path,
                        normalize=normalize_for_matching,
                        evidence_exists=evidence_exists,
                        claim_exists=claim_exists,
                    )
                )

            failures = verify_grouped_record(
                record,
                source_text,
                path,
            )

            if failures:

                issues.extend(failures)

                if field != "work_experience":
                    continue

                cleaned_record = (
                    retain_supported_work_experience(
                        record,
                        source_text,
                        path,
                        failures,
                    )
                )

                if cleaned_record is None:
                    continue

                record = cleaned_record

            accepted.append(
                record.model_dump()
            )

            repairs.extend(
                record_repairs
            )

            retained_items += 1

        filtered[field] = accepted
    # 6. Flag profiles without supported items.

    if retained_items == 0:
        issues.append(
            VerificationIssue(
                path="profile",
                code="no_supported_claims",
                message=(
                    "No supported information "
                    "was retained."
                ),
            )
        )

    # 7. Validate the filtered profile again.

    verified_profile = (
        ResumeProfile.model_validate(filtered)
    )

    return VerificationResult(
        profile=verified_profile,
        checked_items=checked_items,
        retained_items=retained_items,
        issues=tuple(issues),
        repairs=tuple(repairs),
    )


def parse_and_verify_resume(
    normalized_text: str,
    client: OllamaClient | None = None,
) -> VerificationResult:

    profile = parse_resume(
        normalized_text,
        client=client,
    )

    return verify_resume_profile(
        profile,
        normalized_text,
    )

