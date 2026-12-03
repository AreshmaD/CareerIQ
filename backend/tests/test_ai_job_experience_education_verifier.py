import pytest

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.ai.job_experience_education_verifier import (
    parse_experience_context,
    classify_education_context,
    verify_experience_and_education,
)

from app.services.job_description_preprocessing import (
    prepare_job_description,
)


# ==================================================
# 1. TEST HELPERS
# ==================================================


def make_profile(**overrides):

    data = {
        "job_title": None,
        "company": None,
        "location": None,
        "employment_type": None,
        "work_arrangement": None,
        "summary": None,
        "responsibilities": [],
        "skill_requirements": [],
        "experience_requirements": [],
        "education_requirements": [],
        "certification_requirements": [],
        "other_qualifications": [],
    }

    data.update(overrides)

    return JobDescriptionProfile.model_validate(
        data
    )


def make_experience(
    description,
    minimum=None,
    maximum=None,
):

    return {
        "description": description,
        "minimum_years": minimum,
        "maximum_years": maximum,
        "level": "required",
        "evidence": [description],
    }


def make_education(
    description,
    accepts_equivalent=None,
):

    return {
        "description": description,
        "degree": "Master's",
        "field_of_study": "Data Science",
        "accepts_equivalent_experience": (
            accepts_equivalent
        ),
        "level": "required",
        "evidence": [description],
    }


def verify(profile, source):

    prepared = prepare_job_description(
        source
    )

    return verify_experience_and_education(
        profile,
        prepared,
    )


# ==================================================
# 2. SUPPORTED EXPERIENCE DURATIONS
# ==================================================


@pytest.mark.parametrize(
    "statement, minimum, maximum",
    [
        (
            "0-2 years of relevant experience.",
            0.0,
            2.0,
        ),
        (
            "3–5 years of analytics experience.",
            3.0,
            5.0,
        ),
        (
            "At least 2 years of experience.",
            2.0,
            None,
        ),
        (
            "2+ years of experience.",
            2.0,
            None,
        ),
        (
            "At least six months of experience.",
            0.5,
            None,
        ),
        (
            "6-12 months of experience.",
            0.5,
            1.0,
        ),
        (
            "Up to 4 years of experience.",
            None,
            4.0,
        ),
        (
            "2 years of experience.",
            2.0,
            None,
        ),
        (
            "Exactly 2 years of experience.",
            2.0,
            2.0,
        ),
        (
            "Relevant analytics experience.",
            None,
            None,
        ),
        (
            "18 months of experience.",
            1.5,
            None,
        ),
        (
            "Minimum of 3 years of experience.",
            3.0,
            None,
        ),
    ],
)
def test_supported_experience_durations(
    statement,
    minimum,
    maximum,
):

    decision = parse_experience_context(
        statement
    )

    assert decision.minimum_years == minimum

    assert decision.maximum_years == maximum

    assert decision.requires_review is False


# ==================================================
# 3. AMBIGUOUS EXPERIENCE REQUIREMENTS
# ==================================================


@pytest.mark.parametrize(
    "statement",
    [
        "5-2 years of experience.",
        (
            "2 years of Python experience "
            "and 3 years of SQL experience."
        ),
        "At least 3 weeks of experience.",
        (
            "2 years of experience with "
            "Python or 4 with SQL."
        ),
        "Several years of experience.",
        (
            "2 years of experience unless "
            "the candidate has a graduate degree."
        ),
    ],
)
def test_ambiguous_experience_requires_review(
    statement,
):

    decision = parse_experience_context(
        statement
    )

    assert decision.minimum_years is None

    assert decision.maximum_years is None

    assert decision.requires_review is True


# ==================================================
# 4. EDUCATION EQUIVALENCE
# ==================================================


@pytest.mark.parametrize(
    "statement, expected, requires_review",
    [
        (
            "Master's degree in Data Science "
            "or a related field.",
            None,
            False,
        ),
        (
            "Master's degree in Data Science "
            "or equivalent experience.",
            True,
            False,
        ),
        (
            "Equivalent professional experience "
            "is accepted.",
            True,
            False,
        ),
        (
            "Equivalent experience is not accepted.",
            False,
            False,
        ),
        (
            "Equivalent experience may be relevant.",
            None,
            True,
        ),
    ],
)
def test_education_equivalence(
    statement,
    expected,
    requires_review,
):

    decision = classify_education_context(
        statement
    )

    assert (
        decision.accepts_equivalent_experience
        == expected
    )

    assert (
        decision.requires_review
        == requires_review
    )


# ==================================================
# 5. PIPELINE EXPERIENCE CORRECTION
# ==================================================


def test_incorrect_experience_range_is_repaired():

    statement = (
        "0-2 years of relevant experience."
    )

    profile = make_profile(
        experience_requirements=[
            make_experience(
                statement,
                minimum=1.0,
                maximum=3.0,
            )
        ]
    )

    source = (
        "Data Scientist\n"
        "Required Qualifications:\n"
        + statement
    )

    result = verify(profile, source)

    requirement = (
        result.profile.experience_requirements[0]
    )

    assert requirement.minimum_years == 0.0

    assert requirement.maximum_years == 2.0

    assert len(result.repairs) == 2

    assert result.status == "ok"


def test_unsupported_numeric_experience_removed():

    statement = (
        "Relevant analytics experience."
    )

    profile = make_profile(
        experience_requirements=[
            make_experience(
                statement,
                minimum=5.0,
            )
        ]
    )

    source = (
        "Data Scientist\n"
        "Required Qualifications:\n"
        + statement
    )

    result = verify(profile, source)

    requirement = (
        result.profile.experience_requirements[0]
    )

    assert requirement.minimum_years is None

    assert requirement.maximum_years is None

    assert len(result.repairs) == 1


def test_ambiguous_duration_cleared_and_flagged():

    statement = (
        "2 years of Python experience "
        "and 3 years of SQL experience."
    )

    profile = make_profile(
        experience_requirements=[
            make_experience(
                statement,
                minimum=2.0,
                maximum=3.0,
            )
        ]
    )

    source = (
        "Data Scientist\n"
        "Required Qualifications:\n"
        + statement
    )

    result = verify(profile, source)

    requirement = (
        result.profile.experience_requirements[0]
    )

    assert requirement.minimum_years is None

    assert requirement.maximum_years is None

    assert result.status == "review_required"

    assert result.eligible_for_matching is False


# ==================================================
# 6. PIPELINE EDUCATION CORRECTION
# ==================================================


def test_unsupported_equivalence_false_becomes_null():

    statement = (
        "Master's degree in Data Science "
        "or a related field."
    )

    profile = make_profile(
        education_requirements=[
            make_education(
                statement,
                accepts_equivalent=False,
            )
        ]
    )

    source = (
        "Data Scientist\n"
        "Required Qualifications:\n"
        + statement
    )

    original = profile.model_dump()

    result = verify(profile, source)

    requirement = (
        result.profile.education_requirements[0]
    )

    assert (
        requirement.accepts_equivalent_experience
        is None
    )

    assert result.status == "ok"

    assert len(result.repairs) == 1

    assert result.repairs[0].code == (
        "education_equivalence_corrected"
    )

    assert profile.model_dump() == original


def test_explicit_equivalence_acceptance_preserved():

    statement = (
        "Master's degree in Data Science "
        "or equivalent experience."
    )

    profile = make_profile(
        education_requirements=[
            make_education(
                statement,
                accepts_equivalent=True,
            )
        ]
    )

    source = (
        "Data Scientist\n"
        "Required Qualifications:\n"
        + statement
    )

    result = verify(profile, source)

    assert result.profile == profile

    assert result.repairs == ()

    assert result.status == "ok"


# ==================================================
# 7. PREVIOUS VERIFICATION STAGES
# ==================================================


def test_previous_verification_repairs_preserved():

    source = """
Data Scientist

Preferred Qualifications:
Docker and cloud platforms.

Required Qualifications:
0-2 years of relevant experience.
Master's degree in Data Science or a related field.
"""

    profile = make_profile(
        skill_requirements=[
            {
                "skills": [
                    "Docker",
                    "cloud platforms",
                ],
                "relationship": "any_of",
                "level": "required",
                "evidence": [
                    "Docker and cloud platforms."
                ],
            }
        ],
        experience_requirements=[
            make_experience(
                "0-2 years of relevant experience.",
                minimum=1.0,
                maximum=2.0,
            )
        ],
        education_requirements=[
            make_education(
                "Master's degree in Data Science "
                "or a related field.",
                accepts_equivalent=False,
            )
        ],
    )

    result = verify(profile, source)

    assert result.status == "ok"

    assert result.checked_items == 3

    assert result.retained_items == 3

    assert len(result.repairs) == 4

    codes = {
        repair.code
        for repair in result.repairs
    }

    assert codes == {
        "requirement_level_corrected",
        "skill_relationship_corrected",
        "experience_duration_corrected",
        "education_equivalence_corrected",
    }

    assert result.eligible_for_matching is False


def test_unsupported_education_remains_rejected():

    statement = (
        "Master's degree in Data Science."
    )

    profile = make_profile(
        education_requirements=[
            make_education(statement)
        ]
    )

    source = """
Data Analyst

Required Qualifications:
Bachelor's degree in Statistics.
"""

    result = verify(profile, source)

    assert (
        result.profile.education_requirements
        == []
    )

    assert result.status == "review_required"

    assert any(
        issue.code == "evidence_not_found"
        for issue in result.issues
    )