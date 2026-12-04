import json
import math

from dataclasses import dataclass

from app.ai.qualification_matcher import (
    QualificationResult,
)

from app.ai.skill_normalizer import canonical_skill


COMPATIBILITY_SCORING_VERSION = "1.0"

DEFAULT_REQUIRED_WEIGHT = 0.80


# ================================================
# RESULT MODELS
# ================================================

@dataclass(frozen=True)
class QualificationBreakdown:

    level: str

    total: int

    satisfied: int

    not_evidenced: int

    uncertain: int

    @property
    def confirmed_rate(self) -> float | None:

        if self.total == 0:
            return None

        return self.satisfied / self.total

    @property
    def potential_rate(self) -> float | None:

        if self.total == 0:
            return None

        return (
            self.satisfied + self.uncertain
        ) / self.total

    @property
    def assessed_rate(self) -> float | None:

        if self.total == 0:
            return None

        return (
            self.satisfied + self.not_evidenced
        ) / self.total


@dataclass(frozen=True)
class CompatibilityResult:

    score: float | None

    lower_bound: float | None

    upper_bound: float | None

    assessed_coverage: float | None

    required: QualificationBreakdown

    preferred: QualificationBreakdown

    unspecified: QualificationBreakdown

    required_weight: float

    preferred_weight: float

    semantic_candidates: int

    recommendation: str

    explanation: str

    scoring_version: str = (
        COMPATIBILITY_SCORING_VERSION
    )


# ================================================
# DEDUPLICATE QUALIFICATIONS
# ================================================

def collect_scoring_items(
    qualifications: QualificationResult,
) -> list[tuple[str, str]]:

    unique = {}

    def add_item(key, level, status):

        if level not in {
            "required",
            "preferred",
            "unspecified",
        }:

            level = "unspecified"

        if status not in {
            "satisfied",
            "not_evidenced",
            "uncertain",
        }:

            status = "uncertain"

        if key not in unique:

            unique[key] = {
                "levels": set(),
                "statuses": set(),
            }

        unique[key]["levels"].add(level)

        unique[key]["statuses"].add(status)

    # Deduplicate equivalent skill groups.

    for group in qualifications.skill_groups:

        canonical_names = tuple(
            canonical_skill(skill)
            for skill in group.skills
        )

        distinct_names = tuple(
            sorted(set(canonical_names))
        )

        status = group.status

        # Repeated aliases cannot establish
        # a valid multi-skill requirement.

        if len(distinct_names) != len(
            canonical_names
        ):

            status = "uncertain"

        key = (
            "skill",
            group.relationship,
            distinct_names,
        )

        add_item(
            key,
            group.level,
            status,
        )

    # Deduplicate identical non-skill requirements.

    for requirement in (
        qualifications.other_requirements
    ):

        content = {
            key: value
            for key, value
            in requirement.requirement.items()
            if key not in {
                "evidence",
                "level",
            }
        }

        signature = json.dumps(
            content,
            sort_keys=True,
            ensure_ascii=False,
        )

        key = (
            requirement.category,
            signature,
        )

        add_item(
            key,
            requirement.level,
            requirement.status,
        )

    results = []

    for item in unique.values():

        levels = item["levels"]

        statuses = item["statuses"]

        # Conflicting requirement classifications
        # must not become mandatory automatically.

        level = (
            next(iter(levels))
            if len(levels) == 1
            else "unspecified"
        )

        status = (
            next(iter(statuses))
            if len(statuses) == 1
            else "uncertain"
        )

        results.append((level, status))

    return results


# ================================================
# QUALIFICATION BREAKDOWN
# ================================================

def build_breakdown(
    items: list[tuple[str, str]],
    level: str,
) -> QualificationBreakdown:

    statuses = [
        status
        for item_level, status in items
        if item_level == level
    ]

    return QualificationBreakdown(
        level=level,

        total=len(statuses),

        satisfied=statuses.count(
            "satisfied"
        ),

        not_evidenced=statuses.count(
            "not_evidenced"
        ),

        uncertain=statuses.count(
            "uncertain"
        ),
    )


# ================================================
# RESOLVE EFFECTIVE WEIGHTS
# ================================================

def resolve_weights(
    required: QualificationBreakdown,
    preferred: QualificationBreakdown,
    required_weight: float,
) -> tuple[float, float]:

    if required.total and preferred.total:

        return (
            required_weight,
            1.0 - required_weight,
        )

    if required.total:

        return 1.0, 0.0

    if preferred.total:

        return 0.0, 1.0

    return 0.0, 0.0


def to_percentage(value: float) -> float:

    return round(
        max(0.0, min(1.0, value)) * 100,
        2,
    )


# ================================================
# MAIN SCORING ENGINE
# ================================================

def calculate_compatibility(
    qualifications: QualificationResult,
    required_weight: float = (
        DEFAULT_REQUIRED_WEIGHT
    ),
) -> CompatibilityResult:

    if (
        type(required_weight) not in (int, float)
        or not math.isfinite(required_weight)
        or not 0 < required_weight < 1
    ):

        raise ValueError(
            "Required weight must be "
            "strictly between 0 and 1."
        )

    items = collect_scoring_items(
        qualifications
    )

    required = build_breakdown(
        items,
        "required",
    )

    preferred = build_breakdown(
        items,
        "preferred",
    )

    unspecified = build_breakdown(
        items,
        "unspecified",
    )

    rw, pw = resolve_weights(
        required,
        preferred,
        required_weight,
    )

    # Semantic candidates are supporting
    # observations, not qualification credit.

    semantic_candidates = len({
        canonical_skill(match.required_skill)
        for group in qualifications.skill_groups
        for match in group.matches
        if match.match_type == "semantic_candidate"
    })

    shared = {
        "required": required,
        "preferred": preferred,
        "unspecified": unspecified,
        "required_weight": rw,
        "preferred_weight": pw,
        "semantic_candidates": semantic_candidates,
    }

    # No explicit qualifications means
    # no meaningful weighted score.

    if required.total + preferred.total == 0:

        return CompatibilityResult(
            score=None,

            lower_bound=None,

            upper_bound=None,

            assessed_coverage=None,

            recommendation="insufficient_information",

            explanation=(
                "No explicitly required or preferred "
                "qualifications are available for "
                "weighted scoring."
            ),

            **shared,
        )

    categories = (
        (required, rw),
        (preferred, pw),
    )

    lower = sum(
        (category.confirmed_rate or 0.0) * weight
        for category, weight in categories
    )

    upper = sum(
        (category.potential_rate or 0.0) * weight
        for category, weight in categories
    )

    coverage = sum(
        (category.assessed_rate or 0.0) * weight
        for category, weight in categories
    )

    lower_bound = to_percentage(lower)

    upper_bound = to_percentage(upper)

    assessed_coverage = to_percentage(coverage)

    unresolved = (
        required.uncertain
        + preferred.uncertain
    )

    # Do not produce a definitive percentage
    # while explicit qualifications are unresolved.

    score = (
        lower_bound
        if unresolved == 0
        else None
    )

    # Recommendation labels describe evidence,
    # not hiring decisions.

    if required.not_evidenced > 0:

        recommendation = (
            "required_qualification_gaps"
        )

        explanation = (
            "One or more required qualifications "
            "were not established by the resume."
        )

    elif required.uncertain > 0:

        recommendation = (
            "review_required_qualifications"
        )

        explanation = (
            "Some required qualifications remain "
            "uncertain and need confirmation."
        )

    elif required.total == 0:

        recommendation = (
            "preferred_alignment_only"
        )

        explanation = (
            "Alignment is based on preferred "
            "qualifications only."
        )

    else:

        recommendation = (
            "required_alignment_established"
        )

        explanation = (
            "All evaluated required qualifications "
            "are supported by the available profile."
        )

    if unresolved > 0:

        explanation += (
            " A range is reported because some "
            "qualifications remain unresolved."
        )

    return CompatibilityResult(
        score=score,

        lower_bound=lower_bound,

        upper_bound=upper_bound,

        assessed_coverage=assessed_coverage,

        recommendation=recommendation,

        explanation=explanation,

        **shared,
    )