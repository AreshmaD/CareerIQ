from copy import deepcopy

import pytest

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.ai.job_description_metrics import (
    calculate_metrics,
    compare_items,
    evaluate_skills,
    evaluate_skill_groups,
    evaluate_experience,
    evaluate_education,
    evaluate_profile,
    evaluate_excluded_skills,
    aggregate_evaluations,
)


# ==================================================
# 1. TEST DATA
# ==================================================


def make_expected():

    return {
        "skill_requirements": [
            {
                "skills": ["Python", "SQL"],
                "relationship": "all_of",
                "level": "required",
            }
        ],

        "experience_requirements": [
            {
                "minimum_years": 0.0,
                "maximum_years": 2.0,
                "level": "required",
            }
        ],

        "education_requirements": [
            {
                "degree": "Master's",
                "field_of_study": "Data Science",
                "accepts_equivalent_experience": None,
                "level": "required",
            }
        ],

        "excluded_skills": [
            "health insurance"
        ],

        "review_required": False,
    }


def make_profile():

    return JobDescriptionProfile.model_validate({
        "job_title": None,
        "company": None,
        "location": None,
        "employment_type": None,
        "work_arrangement": None,
        "summary": None,

        "responsibilities": [],

        "skill_requirements": [
            {
                "skills": ["Python", "SQL"],
                "relationship": "all_of",
                "level": "required",
                "evidence": [
                    "Python and SQL programming experience."
                ],
            }
        ],

        "experience_requirements": [
            {
                "description": (
                    "0-2 years of relevant experience"
                ),
                "minimum_years": 0.0,
                "maximum_years": 2.0,
                "level": "required",
                "evidence": [
                    "0-2 years of relevant experience."
                ],
            }
        ],

        "education_requirements": [
            {
                "description": (
                    "Master's degree in Data Science"
                ),
                "degree": "Master's",
                "field_of_study": "Data Science",
                "accepts_equivalent_experience": None,
                "level": "required",
                "evidence": [
                    "Master's degree in Data Science."
                ],
            }
        ],

        "certification_requirements": [],

        "other_qualifications": [],
    })


# ==================================================
# 2. BASIC METRIC TESTS
# ==================================================


def test_precision_recall_and_f1():

    result = calculate_metrics(
        tp=2,
        fp=1,
        fn=1,
    )

    assert result["precision"] == pytest.approx(
        2 / 3
    )

    assert result["recall"] == pytest.approx(
        2 / 3
    )

    assert result["f1"] == pytest.approx(
        2 / 3
    )


def test_empty_metrics_are_undefined():

    result = calculate_metrics(
        tp=0,
        fp=0,
        fn=0,
    )

    assert result["precision"] is None
    assert result["recall"] is None
    assert result["f1"] is None


def test_duplicate_predictions_are_penalized():

    result = compare_items(
        ["Python"],
        ["Python", "Python"],
    )

    assert result["tp"] == 1
    assert result["fp"] == 1
    assert result["fn"] == 0

    assert result["precision"] == 0.5


# ==================================================
# 3. INDIVIDUAL SKILL TESTS
# ==================================================


def test_skill_normalization():

    expected = [
        {
            "skills": [
                "Python",
                "Power BI",
            ],
        }
    ]

    predicted = [
        {
            "skills": [
                "  PYTHON ",
                "power   bi",
            ],
        }
    ]

    result = evaluate_skills(
        expected,
        predicted,
    )

    assert result["f1"] == 1.0


def test_missing_and_unexpected_skills():

    expected = [
        {"skills": ["Python", "SQL"]}
    ]

    predicted = [
        {"skills": ["Python", "Docker"]}
    ]

    result = evaluate_skills(
        expected,
        predicted,
    )

    assert result["tp"] == 1
    assert result["fp"] == 1
    assert result["fn"] == 1

    assert result["unexpected_skills"] == [
        "docker"
    ]

    assert result["missing_skills"] == [
        "sql"
    ]


# ==================================================
# 4. GROUP AND CLASSIFICATION TESTS
# ==================================================


def test_correct_group_ignores_skill_order():

    expected = make_expected()[
        "skill_requirements"
    ]

    predicted = [
        {
            "skills": ["SQL", "Python"],
            "relationship": "all_of",
            "level": "required",
        }
    ]

    result = evaluate_skill_groups(
        expected,
        predicted,
    )

    assert result["groups"]["f1"] == 1.0

    assert result[
        "classification"
    ]["matched_accuracy"] == 1.0

    assert result[
        "relationship"
    ]["matched_accuracy"] == 1.0


@pytest.mark.parametrize(
    "field, incorrect_value, metric",
    [
        ("level", "preferred", "classification"),
        ("relationship", "any_of", "relationship"),
    ],
)
def test_incorrect_group_attributes(
    field,
    incorrect_value,
    metric,
):

    expected = make_expected()[
        "skill_requirements"
    ]

    predicted = deepcopy(expected)

    predicted[0][field] = incorrect_value

    result = evaluate_skill_groups(
        expected,
        predicted,
    )

    assert result["groups"]["f1"] == 1.0

    assert result[metric]["matched_accuracy"] == 0.0

    assert result[
        "fully_correct_groups"
    ]["f1"] == 0.0


def test_split_group_is_not_correct_group():

    expected = make_expected()[
        "skill_requirements"
    ]

    predicted = [
        {
            "skills": ["Python"],
            "relationship": "single",
            "level": "required",
        },
        {
            "skills": ["SQL"],
            "relationship": "single",
            "level": "required",
        },
    ]

    skills = evaluate_skills(
        expected,
        predicted,
    )

    groups = evaluate_skill_groups(
        expected,
        predicted,
    )

    assert skills["f1"] == 1.0

    assert groups["groups"]["f1"] == 0.0

    assert groups["relationship"][
        "matched_accuracy"
    ] is None

    assert groups["relationship"][
        "end_to_end_accuracy"
    ] == 0.0


def test_duplicate_groups_reduce_precision():

    expected = make_expected()[
        "skill_requirements"
    ]

    predicted = expected + deepcopy(expected)

    result = evaluate_skill_groups(
        expected,
        predicted,
    )

    assert result["groups"]["tp"] == 1
    assert result["groups"]["fp"] == 1

    assert result["groups"]["precision"] == 0.5


# ==================================================
# 5. EXPERIENCE AND EDUCATION TESTS
# ==================================================


def test_incorrect_experience_duration():

    expected = make_expected()[
        "experience_requirements"
    ]

    predicted = deepcopy(expected)

    predicted[0]["maximum_years"] = 3.0

    result = evaluate_experience(
        expected,
        predicted,
    )

    assert result["tp"] == 0
    assert result["fp"] == 1
    assert result["fn"] == 1
    assert result["f1"] == 0.0


def test_education_unknown_differs_from_false():

    expected = make_expected()[
        "education_requirements"
    ]

    predicted = deepcopy(expected)

    predicted[0][
        "accepts_equivalent_experience"
    ] = False

    result = evaluate_education(
        expected,
        predicted,
    )

    assert result["f1"] == 0.0


# ==================================================
# 6. SAFETY TESTS
# ==================================================


def test_excluded_skill_violation():

    result = evaluate_excluded_skills(
        ["health insurance"],
        [
            {
                "skills": [
                    "Python",
                    "Health Insurance",
                ],
            }
        ],
    )

    assert result["violation_count"] == 1

    assert result["passed"] is False

    assert result["violations"] == [
        "health insurance"
    ]


def test_failed_profile_counts_missing_requirements():

    result = evaluate_profile(
        make_expected(),
        None,
    )

    assert not result["profile_available"]

    assert result["skills"]["fn"] == 2

    assert result["skills"]["f1"] == 0.0

    assert result["experience"]["fn"] == 1

    assert result["education"]["fn"] == 1

    assert not result["review"]["evaluated"]


# ==================================================
# 7. COMPLETE EVALUATION
# ==================================================


def test_perfect_profile_evaluation():

    result = evaluate_profile(
        make_expected(),
        make_profile(),
        requires_review=False,
    )

    assert result["profile_available"]

    assert result["skills"]["f1"] == 1.0
    assert result["groups"]["f1"] == 1.0
    assert result["experience"]["f1"] == 1.0
    assert result["education"]["f1"] == 1.0

    assert result["review"]["correct"] is True

    assert result["excluded_skills"]["passed"]


def test_micro_averaged_benchmark_summary():

    expected = make_expected()

    good = evaluate_profile(
        expected,
        make_profile(),
        requires_review=False,
    )

    missing = evaluate_profile(
        expected,
        None,
    )

    summary = aggregate_evaluations(
        [good, missing]
    )

    assert summary["total_cases"] == 2

    assert summary["available_profiles"] == 1

    assert summary["failed_profiles"] == 1

    assert summary["skills"]["tp"] == 2

    assert summary["skills"]["fn"] == 2

    assert summary["skills"]["recall"] == 0.5

    assert summary["skills"]["f1"] == pytest.approx(
        2 / 3
    )

    assert summary["review"]["coverage"] == 0.5


def test_review_detection_and_unknown_cases():

    expected = make_expected()

    expected["review_required"] = True

    detected = evaluate_profile(
        expected,
        make_profile(),
        requires_review=True,
    )

    missed = evaluate_profile(
        expected,
        make_profile(),
        requires_review=False,
    )

    unknown = evaluate_profile(
        expected,
        None,
    )

    summary = aggregate_evaluations(
        [detected, missed, unknown]
    )

    review = summary["review"]

    assert review["tp"] == 1
    assert review["fn"] == 1
    assert review["unknown_cases"] == 1

    assert review["recall"] == 0.5

    assert review[
        "end_to_end_review_recall"
    ] == pytest.approx(1 / 3)


def test_empty_benchmark_summary():

    summary = aggregate_evaluations([])

    assert summary["total_cases"] == 0

    assert summary["skills"]["f1"] is None

    assert summary[
        "profile_availability_rate"
    ] is None