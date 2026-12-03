import re

from dataclasses import dataclass, replace

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
    ExperienceRequirement,
    EducationRequirement,
)

from app.ai.job_description_verifier import (
    JobDescriptionVerificationResult,
    VerificationNotice,
    normalize_for_matching,
    claim_exists,
)

from app.ai.job_requirement_classifier import (
    find_evidence_contexts,
    NON_QUALIFICATION_SECTIONS,
)

from app.ai.job_skill_relationship_verifier import (
    verify_skill_relationships,
)

from app.services.job_description_preprocessing import (
    PreparedJobDescription,
)


JOB_EXPERIENCE_EDUCATION_VERSION = "1.0"


# ==================================================
# 1. VERIFICATION DECISIONS
# ==================================================


@dataclass(frozen=True)
class ExperienceDecision:
    minimum_years: float | None
    maximum_years: float | None
    reason: str
    requires_review: bool = False


@dataclass(frozen=True)
class EducationDecision:
    accepts_equivalent_experience: bool | None
    reason: str
    requires_review: bool = False


# ==================================================
# 2. NUMERIC EXPERIENCE CONFIGURATION
# ==================================================


NUMBER_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
}


NUMBER = (
    r"(?:\d+(?:\.\d+)?|"
    + "|".join(NUMBER_WORDS)
    + r")"
)


UNIT = r"(?:years?|yrs?|months?|mos?)"


DURATION_PATTERN = re.compile(
    r"\b(?:years?|yrs?|months?|mos?|"
    r"weeks?|days?|decades?)\b"
)


AMBIGUOUS_TAIL_PATTERN = re.compile(
    r"\b(?:and|or|unless|except|without|"
    r"not|no|if|instead|depending|"
    r"years?|months?|weeks?|days?)\b"
    r"|\d"
)


EXPERIENCE_PATTERNS = (
    (
        "range",
        re.compile(
            rf"(?P<minimum>{NUMBER})"
            rf"\s*(?:-|to)\s*"
            rf"(?P<maximum>{NUMBER})"
            rf"\s*(?P<unit>{UNIT})\b"
            rf"(?P<tail>.*)"
        ),
    ),
    (
        "minimum",
        re.compile(
            rf"(?:at least|min(?:imum)?(?: of)?)"
            rf"\s+(?P<minimum>{NUMBER})"
            rf"\s*(?P<unit>{UNIT})\b"
            rf"(?P<tail>.*)"
        ),
    ),
    (
        "minimum",
        re.compile(
            rf"(?P<minimum>{NUMBER})"
            rf"\s*\+\s*(?P<unit>{UNIT})\b"
            rf"(?P<tail>.*)"
        ),
    ),
    (
        "maximum",
        re.compile(
            rf"(?:up to|at most|"
            rf"maximum(?: of)?|no more than)"
            rf"\s+(?P<maximum>{NUMBER})"
            rf"\s*(?P<unit>{UNIT})\b"
            rf"(?P<tail>.*)"
        ),
    ),
    (
        "exact",
        re.compile(
            rf"exactly\s+(?P<minimum>{NUMBER})"
            rf"\s*(?P<unit>{UNIT})\b"
            rf"(?P<tail>.*)"
        ),
    ),
    (
        "bare_duration",
        re.compile(
            rf"(?P<minimum>{NUMBER})"
            rf"\s*(?P<unit>{UNIT})\b"
            rf"(?P<tail>.*)"
        ),
    ),
)


# ==================================================
# 3. EDUCATION EQUIVALENCE CONFIGURATION
# ==================================================


EQUIVALENT_EXPERIENCE = (
    r"equivalent\s+"
    r"(?:(?:professional|work|practical|"
    r"relevant)\s+)*experience"
)


EQUIVALENCE_MENTION_PATTERN = re.compile(
    EQUIVALENT_EXPERIENCE
)


EQUIVALENCE_ACCEPTED_PATTERN = re.compile(
    rf"\b(?:or|and/or)\s+"
    rf"(?:an?\s+)?{EQUIVALENT_EXPERIENCE}\b"
    rf"|"
    rf"\b{EQUIVALENT_EXPERIENCE}\s+"
    rf"(?:is|will be|may be)\s+"
    rf"(?:accepted|considered|allowed)\b"
    rf"|"
    rf"\b{EQUIVALENT_EXPERIENCE}\s+"
    rf"(?:is\s+)?acceptable\b"
)


EQUIVALENCE_REJECTED_PATTERN = re.compile(
    rf"\b{EQUIVALENT_EXPERIENCE}\s+"
    rf"(?:is|will be)\s+not\s+"
    rf"(?:accepted|considered|allowed)\b"
    rf"|"
    rf"\bno\s+{EQUIVALENT_EXPERIENCE}\s+"
    rf"(?:is\s+)?(?:accepted|allowed)\b"
)


# ==================================================
# 4. LOCATE ACTUAL SOURCE CONTEXT
# ==================================================


def get_description_contexts(
    record: ExperienceRequirement | EducationRequirement,
    prepared: PreparedJobDescription,
) -> tuple[str, ...]:

    contexts = set()

    for quote in record.evidence:

        if not claim_exists(
            record.description,
            quote,
        ):
            continue

        found = find_evidence_contexts(
            quote,
            prepared,
        )

        if not found:
            return ()

        for context in found:

            if (
                context.section_type
                in NON_QUALIFICATION_SECTIONS
            ):
                return ()

            contexts.add(
                normalize_for_matching(
                    context.text
                )
            )

    return tuple(sorted(contexts))


# ==================================================
# 5. EXPERIENCE PARSING HELPERS
# ==================================================


def convert_to_years(
    value: str,
    unit: str,
) -> float:

    if value in NUMBER_WORDS:
        number = float(NUMBER_WORDS[value])
    else:
        number = float(value)

    if unit.startswith(("month", "mo")):
        return number / 12

    return number


def ambiguous_experience(
    reason: str,
) -> ExperienceDecision:

    return ExperienceDecision(
        minimum_years=None,
        maximum_years=None,
        reason=reason,
        requires_review=True,
    )


def supported_experience_tail(
    tail: str,
) -> bool:

    tail = tail.strip()

    if not tail:
        return True

    # Reject additional numeric values,
    # conditional clauses and mixed requirements.

    if AMBIGUOUS_TAIL_PATTERN.search(tail):
        return False

    # Support simple experience descriptions.

    pattern = (
        r"(?:of\s+)?"
        r"(?:[a-z][a-z-]*\s+)*"
        r"experience"
        r"(?:\s+(?:in|with|using)\s+"
        r"[a-z][a-z .+#/-]*)?"
    )

    return re.fullmatch(
        pattern,
        tail,
    ) is not None


# ==================================================
# 6. PARSE EXPERIENCE FROM ONE CONTEXT
# ==================================================


def parse_experience_context(
    source_text: str,
) -> ExperienceDecision:

    text = normalize_for_matching(
        source_text
    )

    text = (
        text.replace("–", "-")
        .replace("—", "-")
        .replace("−", "-")
    )

    text = re.sub(
        r"^(?:[-*•]\s*|\d+[.)]\s*)",
        "",
        text,
    ).strip()

    text = text.removesuffix(".").strip()

    # No explicit duration was mentioned.

    if not DURATION_PATTERN.search(text):

        return ExperienceDecision(
            minimum_years=None,
            maximum_years=None,
            reason="no_explicit_duration",
        )

    for kind, pattern in EXPERIENCE_PATTERNS:

        match = pattern.fullmatch(text)

        if match is None:
            continue

        values = match.groupdict()

        tail = values.get("tail", "")

        if not supported_experience_tail(tail):

            return ambiguous_experience(
                "complex_experience_requirement"
            )

        unit = values["unit"]

        minimum = (
            convert_to_years(
                values["minimum"],
                unit,
            )
            if values.get("minimum") is not None
            else None
        )

        maximum = (
            convert_to_years(
                values["maximum"],
                unit,
            )
            if values.get("maximum") is not None
            else None
        )

        if kind == "exact":
            maximum = minimum

        if (
            minimum is not None
            and maximum is not None
            and minimum > maximum
        ):

            return ambiguous_experience(
                "invalid_experience_range"
            )

        return ExperienceDecision(
            minimum_years=minimum,
            maximum_years=maximum,
            reason=f"explicit_duration_{kind}",
        )

    return ambiguous_experience(
        "unsupported_experience_wording"
    )


# ==================================================
# 7. VERIFY COMPLETE EXPERIENCE REQUIREMENT
# ==================================================


def verify_experience_requirement(
    requirement: ExperienceRequirement,
    prepared: PreparedJobDescription,
) -> ExperienceDecision:

    contexts = get_description_contexts(
        requirement,
        prepared,
    )

    if not contexts:

        return ambiguous_experience(
            "experience_context_not_found"
        )

    decisions = [
        parse_experience_context(context)
        for context in contexts
    ]

    for decision in decisions:

        if decision.requires_review:
            return decision

    bounds = {
        (
            decision.minimum_years,
            decision.maximum_years,
        )
        for decision in decisions
    }

    if len(bounds) != 1:

        return ambiguous_experience(
            "conflicting_experience_evidence"
        )

    return decisions[0]


# ==================================================
# 8. VERIFY EDUCATION EQUIVALENCE
# ==================================================


def classify_education_context(
    source_text: str,
) -> EducationDecision:

    text = normalize_for_matching(
        source_text
    )

    accepted = bool(
        EQUIVALENCE_ACCEPTED_PATTERN.search(text)
    )

    rejected = bool(
        EQUIVALENCE_REJECTED_PATTERN.search(text)
    )

    if accepted and rejected:

        return EducationDecision(
            accepts_equivalent_experience=None,
            reason="conflicting_education_equivalence",
            requires_review=True,
        )

    if accepted:

        # Avoid interpreting complicated or
        # conditional alternatives automatically.

        if re.search(
            r"\b(?:unless|except|depending|"
            r"subject to|not|never|no)\b",
            text,
        ):

            return EducationDecision(
                accepts_equivalent_experience=None,
                reason="conditional_education_equivalence",
                requires_review=True,
            )

        return EducationDecision(
            accepts_equivalent_experience=True,
            reason="equivalent_experience_explicitly_accepted",
        )

    if rejected:

        return EducationDecision(
            accepts_equivalent_experience=False,
            reason="equivalent_experience_explicitly_rejected",
        )

    if EQUIVALENCE_MENTION_PATTERN.search(text):

        return EducationDecision(
            accepts_equivalent_experience=None,
            reason="ambiguous_education_equivalence",
            requires_review=True,
        )

    return EducationDecision(
        accepts_equivalent_experience=None,
        reason="education_equivalence_not_specified",
    )


def verify_education_requirement(
    requirement: EducationRequirement,
    prepared: PreparedJobDescription,
) -> EducationDecision:

    contexts = get_description_contexts(
        requirement,
        prepared,
    )

    if not contexts:

        return EducationDecision(
            accepts_equivalent_experience=None,
            reason="education_context_not_found",
            requires_review=True,
        )

    decisions = [
        classify_education_context(context)
        for context in contexts
    ]

    for decision in decisions:

        if decision.requires_review:
            return decision

    values = {
        decision.accepts_equivalent_experience
        for decision in decisions
    }

    if len(values) != 1:

        return EducationDecision(
            accepts_equivalent_experience=None,
            reason="conflicting_education_evidence",
            requires_review=True,
        )

    decision = decisions[0]

    # Separate evidence mentioning equivalent
    # experience may belong to another qualification.
    # Do not automatically associate it with this degree.

    if decision.accepts_equivalent_experience is None:

        for quote in requirement.evidence:

            normalized_quote = (
                normalize_for_matching(quote)
            )

            if (
                EQUIVALENCE_MENTION_PATTERN.search(
                    normalized_quote
                )
                and not claim_exists(
                    requirement.description,
                    quote,
                )
            ):

                return EducationDecision(
                    accepts_equivalent_experience=None,
                    reason="separate_equivalence_evidence",
                    requires_review=True,
                )

    return decision


# ==================================================
# 9. COMPLETE VERIFICATION PIPELINE
# ==================================================


def verify_experience_and_education(
    profile: JobDescriptionProfile,
    prepared: PreparedJobDescription,
) -> JobDescriptionVerificationResult:

    # Run all previous verification stages.

    previous = verify_skill_relationships(
        profile,
        prepared,
    )

    filtered = previous.profile.model_dump()

    issues = list(previous.issues)

    repairs = list(previous.repairs)

    # ----------------------------------------------
    # Experience verification
    # ----------------------------------------------

    updated_experience = []

    for index, requirement in enumerate(
        previous.profile.experience_requirements
    ):

        path = (
            f"relationship_verified."
            f"experience_requirements[{index}]"
        )

        decision = verify_experience_requirement(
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
                        "Experience duration could not "
                        "be safely established."
                    ),
                )
            )

        for field in (
            "minimum_years",
            "maximum_years",
        ):

            old_value = data[field]

            new_value = getattr(
                decision,
                field,
            )

            if old_value != new_value:

                data[field] = new_value

                repairs.append(
                    VerificationNotice(
                        path=f"{path}.{field}",
                        code="experience_duration_corrected",
                        message=(
                            f"Changed {field} from "
                            f"{old_value} to {new_value}. "
                            f"Reason: {decision.reason}."
                        ),
                    )
                )

        updated_experience.append(
            ExperienceRequirement.model_validate(
                data
            ).model_dump()
        )

    filtered["experience_requirements"] = (
        updated_experience
    )

    # ----------------------------------------------
    # Education verification
    # ----------------------------------------------

    updated_education = []

    for index, requirement in enumerate(
        previous.profile.education_requirements
    ):

        path = (
            f"relationship_verified."
            f"education_requirements[{index}]"
            f".accepts_equivalent_experience"
        )

        decision = verify_education_requirement(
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
                        "Education equivalence could not "
                        "be safely established."
                    ),
                )
            )

        old_value = (
            requirement.accepts_equivalent_experience
        )

        new_value = (
            decision.accepts_equivalent_experience
        )

        if old_value != new_value:

            data["accepts_equivalent_experience"] = (
                new_value
            )

            repairs.append(
                VerificationNotice(
                    path=path,
                    code="education_equivalence_corrected",
                    message=(
                        f"Changed equivalent experience "
                        f"from {old_value} to {new_value}. "
                        f"Reason: {decision.reason}."
                    ),
                )
            )

        updated_education.append(
            EducationRequirement.model_validate(
                data
            ).model_dump()
        )

    filtered["education_requirements"] = (
        updated_education
    )

    verified_profile = (
        JobDescriptionProfile.model_validate(
            filtered
        )
    )

    return replace(
        previous,
        profile=verified_profile,
        issues=tuple(issues),
        repairs=tuple(repairs),
    )