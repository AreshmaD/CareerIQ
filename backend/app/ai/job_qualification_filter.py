import re

from dataclasses import replace
from typing import Literal

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
    EvidenceRecord,
)

from app.ai.job_description_verifier import (
    JobDescriptionVerificationResult,
    VerificationNotice,
    GROUPED_TEXT_FIELDS,
    verify_grouped_requirement,
)

from app.ai.job_requirement_classifier import (
    find_evidence_contexts,
)

from app.ai.job_experience_education_verifier import (
    verify_experience_and_education,
)

from app.services.job_description_preprocessing import (
    PreparedJobDescription,
    identify_heading,
)


JOB_QUALIFICATION_FILTER_VERSION = "1.0"


# ==================================================
# 1. FILTER CONFIGURATION
# ==================================================


EXCLUDABLE_SECTIONS = {
    "benefits",
    "compensation",
    "about_company",
}


CANDIDATE_REQUIREMENT_PATTERN = re.compile(
    r"\b(?:"
    r"required|mandatory|must|preferred|"
    r"candidate|applicant|qualification|"
    r"qualifications|eligible|eligibility|"
    r"experience with|experience in|"
    r"knowledge of|familiarity with|"
    r"proficiency in|ability to|should"
    r")\b",
    re.IGNORECASE,
)


FilterDecision = Literal[
    "retain",
    "exclude",
    "review",
]


# ==================================================
# 2. CLASSIFY QUALIFICATION CONTENT
# ==================================================


def classify_qualification_content(
    record: EvidenceRecord,
    field: str,
    prepared: PreparedJobDescription,
) -> FilterDecision:

    # Confirm source support before deciding
    # whether a requirement should be removed.

    accepted, issues, _ = (
        verify_grouped_requirement(
            record=record,
            source_text=prepared.normalized_text,
            path=field,
            text_fields=GROUPED_TEXT_FIELDS[field],
        )
    )

    if accepted is None or issues:
        # Let the existing verifier report
        # unsupported evidence.
        return "retain"

    contexts = []

    for quote in accepted["evidence"]:

        # Section headings alone are not
        # sufficient qualification evidence.

        if identify_heading(quote) is not None:
            continue

        found = find_evidence_contexts(
            quote,
            prepared,
        )

        if not found:
            return "retain"

        contexts.extend(found)

    if not contexts:
        return "retain"

    excluded_contexts = [
        context
        for context in contexts
        if context.section_type
        in EXCLUDABLE_SECTIONS
    ]

    # No evidence comes from unrelated sections.

    if not excluded_contexts:
        return "retain"

    # Evidence exists in both qualification
    # and non-qualification sections.

    if len(excluded_contexts) != len(contexts):
        return "review"

    # A benefits or company section may still
    # contain genuine candidate requirements.
    # Do not automatically remove those cases.

    if any(
        CANDIDATE_REQUIREMENT_PATTERN.search(
            context.text
        )
        for context in excluded_contexts
    ):
        return "review"

    # Every supporting context belongs to
    # an excludable section.

    return "exclude"


# ==================================================
# 3. COMPLETE VERIFICATION PIPELINE
# ==================================================


def verify_and_filter_qualifications(
    profile: JobDescriptionProfile,
    prepared: PreparedJobDescription,
) -> JobDescriptionVerificationResult:

    filtered = profile.model_dump()

    filter_repairs = []

    filter_issues = []

    removed_items = 0

    # ----------------------------------------------
    # Filter every type of candidate qualification.
    # ----------------------------------------------

    for field in GROUPED_TEXT_FIELDS:

        retained_records = []

        for index, record in enumerate(
            getattr(profile, field)
        ):

            path = f"raw_profile.{field}[{index}]"

            decision = classify_qualification_content(
                record=record,
                field=field,
                prepared=prepared,
            )

            if decision == "exclude":

                removed_items += 1

                filter_repairs.append(
                    VerificationNotice(
                        path=path,
                        code=(
                            "unrelated_qualification_removed"
                        ),
                        message=(
                            "Removed a source-supported "
                            "statement belonging exclusively "
                            "to an unrelated job description "
                            "section."
                        ),
                    )
                )

                continue

            if decision == "review":

                filter_issues.append(
                    VerificationNotice(
                        path=path,
                        code=(
                            "ambiguous_qualification_context"
                        ),
                        message=(
                            "Qualification evidence contains "
                            "mixed or potentially relevant "
                            "non-qualification context."
                        ),
                    )
                )

            retained_records.append(
                record.model_dump()
            )

        filtered[field] = retained_records

    # ----------------------------------------------
    # Run all existing verification stages.
    # ----------------------------------------------

    filtered_profile = (
        JobDescriptionProfile.model_validate(
            filtered
        )
    )

    previous = verify_experience_and_education(
        filtered_profile,
        prepared,
    )

    # Include intentionally removed qualifications
    # in the total number of checked items.

    return replace(
        previous,
        checked_items=(
            previous.checked_items + removed_items
        ),
        issues=(
            tuple(filter_issues)
            + previous.issues
        ),
        repairs=(
            tuple(filter_repairs)
            + previous.repairs
        ),
    )