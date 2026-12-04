import pytest

from app.ai.skill_matcher import SkillMatch

from app.ai.qualification_matcher import (
    QualificationResult,
    SkillGroupResult,
    ManualQualificationResult,
)

from app.ai.compatibility_scorer import (
    calculate_compatibility,
)


def group(
    skill,
    status,
    level="required",
):

    return SkillGroupResult(
        skills=(skill,),
        relationship="single",
        level=level,
        status=status,
        matches=(),
        job_evidence=(),
        resume_evidence=(),
        explanation="Test qualification.",
    )


def make_result(*groups, other=()):

    return QualificationResult(
        skill_groups=tuple(groups),
        other_requirements=tuple(other),
    )


def test_all_qualifications_satisfied():

    result = calculate_compatibility(
        make_result(
            group("Python", "satisfied"),
            group("SQL", "satisfied"),
            group(
                "Docker",
                "satisfied",
                "preferred",
            ),
        )
    )

    assert result.score == 100

    assert result.lower_bound == 100

    assert result.upper_bound == 100

    assert result.assessed_coverage == 100


def test_weighted_compatibility_score():

    result = calculate_compatibility(
        make_result(
            group("Python", "satisfied"),
            group("SQL", "not_evidenced"),
            group(
                "Docker",
                "satisfied",
                "preferred",
            ),
        )
    )

    assert result.score == 60

    assert result.required_weight == 0.8

    assert result.recommendation == (
        "required_qualification_gaps"
    )


def test_uncertainty_produces_range():

    result = calculate_compatibility(
        make_result(
            group("Python", "satisfied"),
            group("SQL", "satisfied"),
            group("ML", "satisfied"),
            group("Docker", "uncertain"),
            group(
                "FastAPI",
                "satisfied",
                "preferred",
            ),
            group(
                "Kubernetes",
                "not_evidenced",
                "preferred",
            ),
        )
    )

    assert result.score is None

    assert result.lower_bound == 70

    assert result.upper_bound == 90

    assert result.assessed_coverage == 80


def test_required_only():

    result = calculate_compatibility(
        make_result(
            group("Python", "satisfied"),
            group("SQL", "not_evidenced"),
        )
    )

    assert result.score == 50

    assert result.required_weight == 1

    assert result.preferred_weight == 0


def test_preferred_only():

    result = calculate_compatibility(
        make_result(
            group(
                "Python",
                "satisfied",
                "preferred",
            ),
        )
    )

    assert result.score == 100

    assert result.required_weight == 0

    assert result.preferred_weight == 1

    assert result.recommendation == (
        "preferred_alignment_only"
    )


def test_unspecified_does_not_reduce_score():

    result = calculate_compatibility(
        make_result(
            group("Python", "satisfied"),
            group(
                "Kubernetes",
                "not_evidenced",
                "unspecified",
            ),
        )
    )

    assert result.score == 100

    assert result.unspecified.total == 1


def test_only_unspecified_requirements():

    result = calculate_compatibility(
        make_result(
            group(
                "Python",
                "satisfied",
                "unspecified",
            ),
        )
    )

    assert result.score is None

    assert result.lower_bound is None

    assert result.upper_bound is None

    assert result.recommendation == (
        "insufficient_information"
    )


def test_empty_requirements():

    result = calculate_compatibility(
        make_result()
    )

    assert result.score is None

    assert result.assessed_coverage is None


def test_all_requirements_uncertain():

    result = calculate_compatibility(
        make_result(
            group("Python", "uncertain"),
            group("SQL", "uncertain"),
        )
    )

    assert result.score is None

    assert result.lower_bound == 0

    assert result.upper_bound == 100

    assert result.assessed_coverage == 0


def test_duplicate_alias_groups_not_counted_twice():

    result = calculate_compatibility(
        make_result(
            group("ML", "satisfied"),
            group(
                "Machine Learning",
                "satisfied",
            ),
            group("SQL", "not_evidenced"),
        )
    )

    assert result.required.total == 2

    assert result.score == 50


def test_conflicting_requirement_levels():

    result = calculate_compatibility(
        make_result(
            group("Python", "satisfied"),
            group(
                "Python",
                "satisfied",
                "preferred",
            ),
        )
    )

    assert result.required.total == 0

    assert result.preferred.total == 0

    assert result.unspecified.total == 1

    assert result.score is None


def test_semantic_candidate_receives_no_credit():

    match = SkillMatch(
        required_skill="Azure",
        resume_skill="AWS",
        match_type="semantic_candidate",
        similarity=0.99,
        explanation="Related technologies.",
    )

    skill_group = SkillGroupResult(
        skills=("Azure",),
        relationship="single",
        level="required",
        status="uncertain",
        matches=(match,),
        job_evidence=(),
        resume_evidence=(),
        explanation="Equivalence not established.",
    )

    result = calculate_compatibility(
        make_result(skill_group)
    )

    assert result.score is None

    assert result.lower_bound == 0

    assert result.semantic_candidates == 1


def test_experience_uncertainty_is_preserved():

    experience = ManualQualificationResult(
        category="experience",
        level="required",
        status="uncertain",
        requirement={
            "description": (
                "Three years of Python experience"
            ),
            "minimum_years": 3,
        },
        candidate_evidence=(),
        explanation="Duration requires review.",
    )

    result = calculate_compatibility(
        make_result(
            group("Python", "satisfied"),
            other=(experience,),
        )
    )

    assert result.score is None

    assert result.lower_bound == 50

    assert result.upper_bound == 100

    assert result.required.uncertain == 1


def test_custom_weights():

    result = calculate_compatibility(
        make_result(
            group("Python", "satisfied"),
            group(
                "Docker",
                "not_evidenced",
                "preferred",
            ),
        ),
        required_weight=0.7,
    )

    assert result.score == 70


@pytest.mark.parametrize(
    "weight",
    [
        -0.1,
        0,
        1,
        1.1,
        float("nan"),
        float("inf"),
        True,
    ],
)
def test_invalid_weights(weight):

    with pytest.raises(ValueError):

        calculate_compatibility(
            make_result(),
            required_weight=weight,
        )