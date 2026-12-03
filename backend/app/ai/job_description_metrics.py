import unicodedata

from collections import Counter
from collections.abc import Iterable

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)


JOB_DESCRIPTION_METRICS_VERSION = "1.0"


# ==================================================
# 1. TEXT NORMALIZATION
# ==================================================


def normalize_label(value: str) -> str:

    value = unicodedata.normalize(
        "NFC",
        value,
    )

    value = value.replace("’", "'")

    return " ".join(
        value.casefold().split()
    )


def normalize_optional_label(
    value: str | None,
) -> str | None:

    if value is None:
        return None

    return normalize_label(value)


# ==================================================
# 2. BASIC CLASSIFICATION METRICS
# ==================================================


def safe_divide(
    numerator: int,
    denominator: int,
) -> float | None:

    if denominator == 0:
        return None

    return numerator / denominator


def calculate_metrics(
    tp: int,
    fp: int,
    fn: int,
) -> dict:

    if min(tp, fp, fn) < 0:
        raise ValueError(
            "Metric counts cannot be negative."
        )

    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,

        "precision": safe_divide(
            tp,
            tp + fp,
        ),

        "recall": safe_divide(
            tp,
            tp + fn,
        ),

        "f1": safe_divide(
            2 * tp,
            2 * tp + fp + fn,
        ),
    }


def compare_items(
    expected: Iterable,
    predicted: Iterable,
) -> dict:

    expected_counts = Counter(expected)
    predicted_counts = Counter(predicted)

    tp = sum(
        (expected_counts & predicted_counts).values()
    )

    fp = sum(
        (predicted_counts - expected_counts).values()
    )

    fn = sum(
        (expected_counts - predicted_counts).values()
    )

    return calculate_metrics(
        tp=tp,
        fp=fp,
        fn=fn,
    )


# ==================================================
# 3. INDIVIDUAL SKILL EXTRACTION
# ==================================================


def collect_skills(
    requirements: list[dict],
) -> set[str]:

    return {
        normalize_label(skill)

        for requirement in requirements

        for skill in requirement["skills"]
    }


def evaluate_skills(
    expected: list[dict],
    predicted: list[dict],
) -> dict:

    expected_skills = collect_skills(expected)

    predicted_skills = collect_skills(predicted)

    result = compare_items(
        expected_skills,
        predicted_skills,
    )

    result["correct_skills"] = sorted(
        expected_skills & predicted_skills
    )

    result["unexpected_skills"] = sorted(
        predicted_skills - expected_skills
    )

    result["missing_skills"] = sorted(
        expected_skills - predicted_skills
    )

    return result


# ==================================================
# 4. SKILL REQUIREMENT GROUPS
# ==================================================


def skill_group_key(
    requirement: dict,
) -> tuple[str, ...]:

    return tuple(
        sorted({
            normalize_label(skill)
            for skill in requirement["skills"]
        })
    )


def group_accuracy(
    correct: int,
    matched: int,
    expected: int,
    predicted: int,
) -> dict:

    return {
        "correct": correct,

        "matched_groups": matched,

        "expected_groups": expected,

        "predicted_groups": predicted,

        "matched_accuracy": safe_divide(
            correct,
            matched,
        ),

        "end_to_end_accuracy": safe_divide(
            correct,
            expected,
        ),
    }


def evaluate_skill_groups(
    expected: list[dict],
    predicted: list[dict],
) -> dict:

    expected_keys = [
        skill_group_key(item)
        for item in expected
    ]

    predicted_keys = [
        skill_group_key(item)
        for item in predicted
    ]

    groups = compare_items(
        expected_keys,
        predicted_keys,
    )

    matched = groups["tp"]

    classification = compare_items(
        [
            (
                skill_group_key(item),
                item["level"],
            )
            for item in expected
        ],
        [
            (
                skill_group_key(item),
                item["level"],
            )
            for item in predicted
        ],
    )

    relationship = compare_items(
        [
            (
                skill_group_key(item),
                item["relationship"],
            )
            for item in expected
        ],
        [
            (
                skill_group_key(item),
                item["relationship"],
            )
            for item in predicted
        ],
    )

    fully_correct = compare_items(
        [
            (
                skill_group_key(item),
                item["level"],
                item["relationship"],
            )
            for item in expected
        ],
        [
            (
                skill_group_key(item),
                item["level"],
                item["relationship"],
            )
            for item in predicted
        ],
    )

    return {
        "groups": groups,

        "classification": group_accuracy(
            correct=classification["tp"],
            matched=matched,
            expected=len(expected),
            predicted=len(predicted),
        ),

        "relationship": group_accuracy(
            correct=relationship["tp"],
            matched=matched,
            expected=len(expected),
            predicted=len(predicted),
        ),

        "fully_correct_groups": fully_correct,
    }


# ==================================================
# 5. EXPERIENCE REQUIREMENTS
# ==================================================


def experience_key(
    requirement: dict,
) -> tuple:

    return (
        requirement["minimum_years"],
        requirement["maximum_years"],
        requirement["level"],
    )


def evaluate_experience(
    expected: list[dict],
    predicted: list[dict],
) -> dict:

    return compare_items(
        [
            experience_key(item)
            for item in expected
        ],
        [
            experience_key(item)
            for item in predicted
        ],
    )


# ==================================================
# 6. EDUCATION REQUIREMENTS
# ==================================================


def education_key(
    requirement: dict,
) -> tuple:

    return (
        normalize_optional_label(
            requirement["degree"]
        ),

        normalize_optional_label(
            requirement["field_of_study"]
        ),

        requirement[
            "accepts_equivalent_experience"
        ],

        requirement["level"],
    )


def evaluate_education(
    expected: list[dict],
    predicted: list[dict],
) -> dict:

    return compare_items(
        [
            education_key(item)
            for item in expected
        ],
        [
            education_key(item)
            for item in predicted
        ],
    )


# ==================================================
# 7. EXCLUDED SKILL DETECTION
# ==================================================


def evaluate_excluded_skills(
    excluded_skills: list[str],
    predicted: list[dict],
) -> dict:

    prohibited = {
        normalize_label(skill)
        for skill in excluded_skills
    }

    extracted = collect_skills(predicted)

    violations = sorted(
        prohibited & extracted
    )

    return {
        "violation_count": len(violations),

        "violations": violations,

        "passed": not violations,
    }


# ==================================================
# 8. HUMAN REVIEW DETECTION
# ==================================================


def evaluate_review(
    expected: bool,
    predicted: bool | None,
) -> dict:

    return {
        "expected": expected,

        "predicted": predicted,

        "evaluated": predicted is not None,

        "correct": (
            expected == predicted
            if predicted is not None
            else None
        ),
    }


# ==================================================
# 9. EVALUATE ONE COMPLETE PROFILE
# ==================================================


def evaluate_profile(
    expected: dict,
    profile: JobDescriptionProfile | None,
    *,
    requires_review: bool | None = None,
) -> dict:

    if profile is None:

        # A failed extraction contributes missing
        # expected qualifications instead of being
        # silently removed from the benchmark.

        predicted = {
            "skill_requirements": [],
            "experience_requirements": [],
            "education_requirements": [],
        }

    else:

        predicted = profile.model_dump(
            mode="json"
        )

    groups = evaluate_skill_groups(
        expected["skill_requirements"],
        predicted["skill_requirements"],
    )

    return {
        "profile_available": profile is not None,

        "skills": evaluate_skills(
            expected["skill_requirements"],
            predicted["skill_requirements"],
        ),

        "groups": groups["groups"],

        "classification": groups["classification"],

        "relationship": groups["relationship"],

        "fully_correct_groups": (
            groups["fully_correct_groups"]
        ),

        "experience": evaluate_experience(
            expected["experience_requirements"],
            predicted["experience_requirements"],
        ),

        "education": evaluate_education(
            expected["education_requirements"],
            predicted["education_requirements"],
        ),

        "excluded_skills": evaluate_excluded_skills(
            expected["excluded_skills"],
            predicted["skill_requirements"],
        ),

        "review": evaluate_review(
            expected["review_required"],
            requires_review,
        ),
    }


# ==================================================
# 10. AGGREGATE MICRO-AVERAGED METRICS
# ==================================================


def aggregate_metrics(
    results: list[dict],
    field: str,
) -> dict:

    return calculate_metrics(
        tp=sum(
            item[field]["tp"]
            for item in results
        ),

        fp=sum(
            item[field]["fp"]
            for item in results
        ),

        fn=sum(
            item[field]["fn"]
            for item in results
        ),
    )


def aggregate_group_accuracy(
    results: list[dict],
    field: str,
) -> dict:

    return group_accuracy(
        correct=sum(
            item[field]["correct"]
            for item in results
        ),

        matched=sum(
            item[field]["matched_groups"]
            for item in results
        ),

        expected=sum(
            item[field]["expected_groups"]
            for item in results
        ),

        predicted=sum(
            item[field]["predicted_groups"]
            for item in results
        ),
    )


# ==================================================
# 11. AGGREGATE REVIEW DETECTION
# ==================================================


def aggregate_review(
    results: list[dict],
) -> dict:

    reviews = [
        item["review"]
        for item in results
    ]

    evaluated = [
        item
        for item in reviews
        if item["evaluated"]
    ]

    tp = sum(
        item["expected"]
        and item["predicted"] is True
        for item in evaluated
    )

    fp = sum(
        not item["expected"]
        and item["predicted"] is True
        for item in evaluated
    )

    fn = sum(
        item["expected"]
        and item["predicted"] is False
        for item in evaluated
    )

    tn = sum(
        not item["expected"]
        and item["predicted"] is False
        for item in evaluated
    )

    unknown = len(reviews) - len(evaluated)

    expected_review_count = sum(
        item["expected"]
        for item in reviews
    )

    return {
        **calculate_metrics(tp, fp, fn),

        "tn": tn,

        "evaluated_cases": len(evaluated),

        "unknown_cases": unknown,

        "expected_review_cases": expected_review_count,

        "coverage": safe_divide(
            len(evaluated),
            len(reviews),
        ),

        "accuracy": safe_divide(
            tp + tn,
            len(evaluated),
        ),

        "end_to_end_review_recall": (
            safe_divide(tp, expected_review_count)
            if evaluated
            else None
        ),
    }


# ==================================================
# 12. COMPLETE BENCHMARK SUMMARY
# ==================================================


def aggregate_evaluations(
    results: list[dict],
) -> dict:

    available = sum(
        item["profile_available"]
        for item in results
    )

    return {
        "metrics_version": (
            JOB_DESCRIPTION_METRICS_VERSION
        ),

        "total_cases": len(results),

        "available_profiles": available,

        "failed_profiles": (
            len(results) - available
        ),

        "profile_availability_rate": safe_divide(
            available,
            len(results),
        ),

        "skills": aggregate_metrics(
            results,
            "skills",
        ),

        "groups": aggregate_metrics(
            results,
            "groups",
        ),

        "classification": aggregate_group_accuracy(
            results,
            "classification",
        ),

        "relationship": aggregate_group_accuracy(
            results,
            "relationship",
        ),

        "fully_correct_groups": aggregate_metrics(
            results,
            "fully_correct_groups",
        ),

        "experience": aggregate_metrics(
            results,
            "experience",
        ),

        "education": aggregate_metrics(
            results,
            "education",
        ),

        "excluded_skill_violations": sum(
            item["excluded_skills"]["violation_count"]
            for item in results
        ),

        "review": aggregate_review(
            results
        ),
    }