import pytest

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.ai.job_requirement_classifier import (
    find_evidence_contexts,
    verify_requirement_classifications,
)

from app.services.job_description_preprocessing import (
    prepare_job_description,
)


# ==================================================
# 1. TEST DATA
# ==================================================


SOURCE = """
Associate Data Scientist
Example Health Analytics

Responsibilities:
Develop data pipelines using Python.

Required Qualifications:
Python and SQL.
At least 2 years of analytics experience.
Bachelor's degree in Data Science.

Preferred Qualifications:
Docker and cloud platforms.
FastAPI or Flask.
AWS is preferred.

Qualifications:
Experience with Tableau.

Benefits:
Health insurance and paid time off.
"""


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


def make_skill(
    skills,
    evidence,
    level="required",
    relationship="single",
):

    return {
        "skills": skills,
        "evidence": evidence,
        "level": level,
        "relationship": relationship,
    }


def verify(profile, source=SOURCE):

    prepared = prepare_job_description(
        source
    )

    return verify_requirement_classifications(
        profile,
        prepared,
    )


# ==================================================
# 2. SECTION-BASED CLASSIFICATION
# ==================================================


def test_correct_required_level_preserved():

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["Python", "SQL"],
                ["Python and SQL."],
                relationship="all_of",
            )
        ]
    )

    result = verify(profile)

    assert result.status == "ok"

    assert (
        result.profile.skill_requirements[0].level
        == "required"
    )

    assert result.repairs == ()


def test_preferred_level_is_corrected():

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["Docker", "cloud platforms"],
                ["Docker and cloud platforms."],
                level="required",
                relationship="all_of",
            )
        ]
    )

    result = verify(profile)

    assert result.status == "ok"

    assert (
        result.profile.skill_requirements[0].level
        == "preferred"
    )

    assert len(result.repairs) == 1

    assert result.repairs[0].code == (
        "requirement_level_corrected"
    )


def test_required_level_is_corrected():

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["Python", "SQL"],
                ["Python and SQL."],
                level="preferred",
                relationship="all_of",
            )
        ]
    )

    result = verify(profile)

    assert (
        result.profile.skill_requirements[0].level
        == "required"
    )


def test_general_qualification_is_unspecified():

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["Tableau"],
                ["Experience with Tableau."],
            )
        ]
    )

    result = verify(profile)

    assert (
        result.profile.skill_requirements[0].level
        == "unspecified"
    )

    assert result.status == "ok"


# ==================================================
# 3. EXPLICIT WORDING
# ==================================================


@pytest.mark.parametrize(
    "heading, statement, expected",
    [
        (
            "Required Qualifications:",
            "AWS is preferred.",
            "preferred",
        ),
        (
            "Preferred Qualifications:",
            "AWS is required.",
            "required",
        ),
        (
            "Required Qualifications:",
            "AWS is preferred but not required.",
            "preferred",
        ),
    ],
)
def test_explicit_wording_overrides_heading(
    heading,
    statement,
    expected,
):

    source = (
        "Data Scientist\n"
        + heading
        + "\n"
        + statement
    )

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["AWS"],
                [statement],
                level="unspecified",
            )
        ]
    )

    result = verify(
        profile,
        source,
    )

    assert (
        result.profile.skill_requirements[0].level
        == expected
    )

    assert result.status == "ok"


def test_short_evidence_uses_surrounding_line():

    source = (
        "Data Scientist\n"
        "Required Qualifications:\n"
        "AWS is preferred but not required."
    )

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["AWS"],
                ["AWS"],
            )
        ]
    )

    result = verify(
        profile,
        source,
    )

    assert (
        result.profile.skill_requirements[0].level
        == "preferred"
    )


def test_not_required_alone_requires_review():

    source = (
        "Data Scientist\n"
        "Required Qualifications:\n"
        "AWS is not required."
    )

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["AWS"],
                ["AWS is not required."],
            )
        ]
    )

    result = verify(
        profile,
        source,
    )

    assert result.status == "review_required"

    assert (
        result.profile.skill_requirements[0].level
        == "unspecified"
    )


# ==================================================
# 4. AMBIGUOUS EVIDENCE
# ==================================================


def test_duplicate_evidence_in_conflicting_sections():

    source = """
Data Scientist

Required Qualifications:
Python experience.

Preferred Qualifications:
Python experience.
"""

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["Python"],
                ["Python experience."],
            )
        ]
    )

    result = verify(
        profile,
        source,
    )

    assert result.status == "review_required"

    assert (
        result.profile.skill_requirements[0].level
        == "unspecified"
    )

    assert any(
        issue.code == "conflicting_section_context"
        for issue in result.issues
    )


def test_conflicting_explicit_wording():

    source = """
Data Scientist

Qualifications:
AWS is required and preferred.
"""

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["AWS"],
                ["AWS is required and preferred."],
            )
        ]
    )

    result = verify(
        profile,
        source,
    )

    assert result.status == "review_required"

    assert any(
        issue.code == "conflicting_requirement_wording"
        for issue in result.issues
    )


def test_responsibility_is_not_mandatory_qualification():

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["Python"],
                [
                    "Develop data pipelines using Python."
                ],
            )
        ]
    )

    result = verify(profile)

    assert result.status == "review_required"

    assert (
        result.profile.skill_requirements[0].level
        == "unspecified"
    )

    assert any(
        issue.code == "non_qualification_section"
        for issue in result.issues
    )


def test_benefits_are_flagged_for_review():

    profile = make_profile(
        other_qualifications=[
            {
                "description": (
                    "Health insurance and paid time off."
                ),
                "level": "preferred",
                "evidence": [
                    "Health insurance and paid time off."
                ],
            }
        ]
    )

    result = verify(profile)

    assert result.status == "review_required"

    assert (
        result.profile.other_qualifications[0].level
        == "unspecified"
    )

    assert any(
        issue.code == "non_qualification_section"
        for issue in result.issues
    )


# ==================================================
# 5. EVIDENCE CONTEXT
# ==================================================


def test_heading_alone_is_not_evidence_context():

    prepared = prepare_job_description(
        SOURCE
    )

    contexts = find_evidence_contexts(
        "Required Qualifications:",
        prepared,
    )

    assert contexts == ()


def test_heading_and_claim_in_same_quote():

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["Python", "SQL"],
                [
                    "Required Qualifications:\n"
                    "Python and SQL."
                ],
                level="preferred",
                relationship="all_of",
            )
        ]
    )

    result = verify(profile)

    assert result.status == "ok"

    assert (
        result.profile.skill_requirements[0].level
        == "required"
    )


def test_multiline_evidence_context():

    source = """
Data Scientist

Preferred Qualifications:
Experience with Docker
and cloud platforms.
"""

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["Docker", "cloud platforms"],
                [
                    "Experience with Docker "
                    "and cloud platforms."
                ],
                relationship="all_of",
            )
        ]
    )

    result = verify(
        profile,
        source,
    )

    assert result.status == "ok"

    assert (
        result.profile.skill_requirements[0].level
        == "preferred"
    )


# ==================================================
# 6. EXPERIENCE AND EDUCATION CLASSIFICATION
# ==================================================


def test_experience_level_is_corrected():

    profile = make_profile(
        experience_requirements=[
            {
                "description": (
                    "At least 2 years of analytics experience."
                ),
                "minimum_years": 2.0,
                "maximum_years": None,
                "level": "preferred",
                "evidence": [
                    "At least 2 years of analytics experience."
                ],
            }
        ]
    )

    result = verify(profile)

    requirement = (
        result.profile.experience_requirements[0]
    )

    assert requirement.level == "required"

    assert requirement.minimum_years == 2.0


def test_education_level_is_corrected():

    profile = make_profile(
        education_requirements=[
            {
                "description": (
                    "Bachelor's degree in Data Science."
                ),
                "degree": "Bachelor's degree",
                "field_of_study": "Data Science",
                "accepts_equivalent_experience": None,
                "level": "unspecified",
                "evidence": [
                    "Bachelor's degree in Data Science."
                ],
            }
        ]
    )

    result = verify(profile)

    assert (
        result.profile.education_requirements[0].level
        == "required"
    )


# ==================================================
# 7. PIPELINE SAFEGUARDS
# ==================================================


def test_unsupported_skill_remains_rejected():

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["Kubernetes"],
                ["Kubernetes is required."],
            )
        ]
    )

    result = verify(profile)

    assert result.profile.skill_requirements == []

    assert result.status == "review_required"

    assert any(
        issue.code == "evidence_not_found"
        for issue in result.issues
    )


def test_original_profile_is_not_modified():

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["Docker", "cloud platforms"],
                ["Docker and cloud platforms."],
                relationship="all_of",
            )
        ]
    )

    original = profile.model_dump()

    result = verify(profile)

    assert profile.model_dump() == original

    assert (
        result.profile.skill_requirements[0].level
        == "preferred"
    )


def test_relationship_is_not_modified():

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["Docker", "cloud platforms"],
                ["Docker and cloud platforms."],
                relationship="any_of",
            )
        ]
    )

    result = verify(profile)

    requirement = (
        result.profile.skill_requirements[0]
    )

    assert requirement.level == "preferred"

    assert requirement.relationship == "any_of"

    assert result.eligible_for_matching is False


def test_matching_remains_disabled():

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["Python", "SQL"],
                ["Python and SQL."],
                relationship="all_of",
            )
        ]
    )

    result = verify(profile)

    assert result.status == "ok"

    assert result.eligible_for_matching is False

    assert result.checked_items == 1

    assert result.retained_items == 1