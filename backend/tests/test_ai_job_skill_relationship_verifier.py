import pytest

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.ai.job_skill_relationship_verifier import (
    classify_skill_context,
    verify_skill_relationships,
)

from app.services.job_description_preprocessing import (
    prepare_job_description,
)


# ==================================================
# 1. TEST HELPERS
# ==================================================


def make_profile(
    skills,
    evidence,
    relationship="all_of",
    level="preferred",
):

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
                "skills": skills,
                "evidence": evidence,
                "relationship": relationship,
                "level": level,
            }
        ],
        "experience_requirements": [],
        "education_requirements": [],
        "certification_requirements": [],
        "other_qualifications": [],
    })


def verify(profile, source):

    prepared = prepare_job_description(
        source
    )

    return verify_skill_relationships(
        profile,
        prepared,
    )


# ==================================================
# 2. SUPPORTED RELATIONSHIPS
# ==================================================


@pytest.mark.parametrize(
    "skills, source, expected",
    [
        (
            ["Docker", "cloud platforms"],
            "Familiarity with Docker and cloud platforms.",
            "all_of",
        ),
        (
            ["FastAPI", "Flask"],
            "Experience with FastAPI or Flask.",
            "any_of",
        ),
        (
            ["SQL", "Python"],
            "Python and SQL programming experience.",
            "all_of",
        ),
        (
            ["Python", "SQL", "R"],
            "Python, SQL, and R.",
            "all_of",
        ),
        (
            ["Python", "SQL", "R"],
            "Python, SQL, or R.",
            "any_of",
        ),
        (
            ["Python", "SQL", "R"],
            "Python and SQL and R.",
            "all_of",
        ),
        (
            ["C++", "C#"],
            "Experience with C++ and C#.",
            "all_of",
        ),
        (
            ["AWS", "Azure"],
            "Experience with either AWS or Azure.",
            "any_of",
        ),
        (
            ["Python", "SQL"],
            "Knowledge of both Python and SQL.",
            "all_of",
        ),
    ],
)
def test_supported_relationships(
    skills,
    source,
    expected,
):

    decision = classify_skill_context(
        skills,
        source,
    )

    assert decision.relationship == expected

    assert decision.requires_review is False


# ==================================================
# 3. AMBIGUOUS RELATIONSHIPS
# ==================================================


@pytest.mark.parametrize(
    "skills, source",
    [
        (
            ["Python", "SQL", "R"],
            "Python, SQL, R.",
        ),
        (
            ["Python", "AWS", "Azure"],
            "Python and either AWS or Azure.",
        ),
        (
            ["Python", "SQL"],
            "Python and/or SQL.",
        ),
        (
            ["Python", "SQL"],
            "Python and SQL or R.",
        ),
        (
            ["Python", "SQL", "R"],
            "Python and SQL or R.",
        ),
        (
            ["AWS", "Azure"],
            "AWS and Azure are not required.",
        ),
        (
            ["AWS", "Azure"],
            "Either AWS and Azure.",
        ),
        (
            ["Python", "SQL"],
            "Python and Python and SQL.",
        ),
    ],
)
def test_ambiguous_relationships(
    skills,
    source,
):

    decision = classify_skill_context(
        skills,
        source,
    )

    assert decision.relationship == (
        "unspecified"
    )

    assert decision.requires_review is True


# ==================================================
# 4. PIPELINE CORRECTION
# ==================================================


def test_incorrect_or_is_corrected_to_and():

    statement = (
        "Familiarity with Docker and cloud platforms."
    )

    source = (
        "Data Scientist\n"
        "Preferred Qualifications:\n"
        + statement
    )

    profile = make_profile(
        skills=["Docker", "cloud platforms"],
        evidence=[statement],
        relationship="any_of",
    )

    result = verify(
        profile,
        source,
    )

    requirement = (
        result.profile.skill_requirements[0]
    )

    assert requirement.relationship == "all_of"

    assert result.status == "ok"

    assert len(result.repairs) == 1

    assert result.repairs[0].code == (
        "skill_relationship_corrected"
    )


def test_incorrect_and_is_corrected_to_or():

    source = """
Data Scientist

Required Qualifications:
Experience with Python or R.
"""

    profile = make_profile(
        skills=["Python", "R"],
        evidence=[
            "Experience with Python or R."
        ],
        relationship="all_of",
        level="required",
    )

    result = verify(
        profile,
        source,
    )

    assert (
        result.profile.skill_requirements[0]
        .relationship
        == "any_of"
    )


def test_single_skill_relationship_is_corrected():

    source = """
Data Scientist

Required Qualifications:
Knowledge of machine learning algorithms.
"""

    profile = make_profile(
        skills=["machine learning algorithms"],
        evidence=[
            "Knowledge of machine learning algorithms."
        ],
        relationship="unspecified",
        level="required",
    )

    result = verify(
        profile,
        source,
    )

    assert (
        result.profile.skill_requirements[0]
        .relationship
        == "single"
    )

    assert result.status == "ok"


def test_correct_relationship_is_preserved():

    source = """
Data Scientist

Preferred Qualifications:
FastAPI or Flask.
"""

    profile = make_profile(
        skills=["FastAPI", "Flask"],
        evidence=["FastAPI or Flask."],
        relationship="any_of",
    )

    result = verify(
        profile,
        source,
    )

    assert result.status == "ok"

    assert result.repairs == ()

    assert result.profile == profile


# ==================================================
# 5. AMBIGUOUS GROUPS AND SOURCE CONTEXT
# ==================================================


def test_mixed_relationship_requires_review():

    source = """
Data Scientist

Required Qualifications:
Python and either AWS or Azure.
"""

    profile = make_profile(
        skills=["Python", "AWS", "Azure"],
        evidence=[
            "Python and either AWS or Azure."
        ],
        relationship="all_of",
        level="required",
    )

    result = verify(
        profile,
        source,
    )

    assert result.status == "review_required"

    assert (
        result.profile.skill_requirements[0]
        .relationship
        == "unspecified"
    )

    assert result.issues


def test_short_evidence_uses_complete_source_context():

    source = """
Data Scientist

Preferred Qualifications:
Familiarity with Docker and cloud platforms.
"""

    profile = make_profile(
        skills=["Docker", "cloud platforms"],
        evidence=["Docker", "cloud platforms"],
        relationship="any_of",
    )

    result = verify(
        profile,
        source,
    )

    assert (
        result.profile.skill_requirements[0]
        .relationship
        == "all_of"
    )

    assert result.status == "ok"


def test_separate_skill_statements_require_review():

    source = """
Data Scientist

Required Qualifications:
Python experience.
SQL experience.
"""

    profile = make_profile(
        skills=["Python", "SQL"],
        evidence=[
            "Python experience.",
            "SQL experience.",
        ],
        relationship="any_of",
        level="required",
    )

    result = verify(
        profile,
        source,
    )

    assert result.status == "review_required"

    assert (
        result.profile.skill_requirements[0]
        .relationship
        == "unspecified"
    )


def test_conflicting_relationship_contexts():

    source = """
Data Scientist

Preferred Qualifications:
Python and SQL.
Python or SQL.
"""

    profile = make_profile(
        skills=["Python", "SQL"],
        evidence=[
            "Python and SQL.",
            "Python or SQL.",
        ],
        relationship="all_of",
    )

    result = verify(
        profile,
        source,
    )

    assert result.status == "review_required"

    assert any(
        issue.code
        == "conflicting_relationship_evidence"
        for issue in result.issues
    )


# ==================================================
# 6. PIPELINE SAFEGUARDS
# ==================================================


def test_previous_classification_repairs_preserved():

    source = """
Data Scientist

Preferred Qualifications:
Docker and cloud platforms.
"""

    profile = make_profile(
        skills=["Docker", "cloud platforms"],
        evidence=[
            "Docker and cloud platforms."
        ],
        relationship="any_of",
        level="required",
    )

    original = profile.model_dump()

    result = verify(
        profile,
        source,
    )

    requirement = (
        result.profile.skill_requirements[0]
    )

    assert requirement.level == "preferred"

    assert requirement.relationship == "all_of"

    assert len(result.repairs) == 2

    assert profile.model_dump() == original

    assert result.eligible_for_matching is False

    assert result.checked_items == 1

    assert result.retained_items == 1


def test_unsupported_evidence_remains_rejected():

    source = """
Data Scientist

Required Qualifications:
Python experience.
"""

    profile = make_profile(
        skills=["Python", "Kubernetes"],
        evidence=[
            "Python and Kubernetes."
        ],
        relationship="all_of",
        level="required",
    )

    result = verify(
        profile,
        source,
    )

    assert result.profile.skill_requirements == []

    assert result.status == "review_required"

    assert any(
        issue.code == "evidence_not_found"
        for issue in result.issues
    )

    assert result.eligible_for_matching is False