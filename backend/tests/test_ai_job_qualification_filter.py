import pytest

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.ai.job_qualification_filter import (
    verify_and_filter_qualifications,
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


def make_qualification(
    description,
    level="preferred",
    evidence=None,
):

    return {
        "description": description,
        "level": level,
        "evidence": (
            evidence
            if evidence is not None
            else [description]
        ),
    }


def make_skill(
    skills,
    evidence,
    relationship="single",
    level="required",
):

    return {
        "skills": skills,
        "evidence": evidence,
        "relationship": relationship,
        "level": level,
    }


def verify(profile, source):

    prepared = prepare_job_description(
        source
    )

    return verify_and_filter_qualifications(
        profile,
        prepared,
    )


# ==================================================
# 2. REMOVE UNRELATED CONTENT
# ==================================================


@pytest.mark.parametrize(
    "heading, statement",
    [
        (
            "Benefits:",
            "Health insurance and paid time off.",
        ),
        (
            "Compensation:",
            "Annual salary of $90,000.",
        ),
        (
            "About the Company:",
            "We serve customers across Minnesota.",
        ),
    ],
)
def test_unrelated_qualification_removed(
    heading,
    statement,
):

    source = (
        "Data Scientist\n"
        + heading
        + "\n"
        + statement
    )

    profile = make_profile(
        job_title={
            "value": "Data Scientist",
            "evidence": "Data Scientist",
        },
        other_qualifications=[
            make_qualification(statement)
        ],
    )

    result = verify(profile, source)

    assert result.profile.other_qualifications == []

    assert result.checked_items == 2

    assert result.retained_items == 1

    assert result.excluded_items == 1

    assert result.status == "ok"

    assert result.repairs[0].code == (
        "unrelated_qualification_removed"
    )


def test_company_technology_is_not_candidate_skill():

    source = """
Data Scientist

About the Company:
Our team uses Python.
"""

    profile = make_profile(
        job_title={
            "value": "Data Scientist",
            "evidence": "Data Scientist",
        },
        skill_requirements=[
            make_skill(
                ["Python"],
                ["Our team uses Python."],
            )
        ],
    )

    result = verify(profile, source)

    assert result.profile.skill_requirements == []

    assert result.excluded_items == 1

    assert result.status == "ok"


# ==================================================
# 3. PRESERVE REAL QUALIFICATIONS
# ==================================================


def test_insurance_domain_knowledge_is_preserved():

    statement = (
        "Knowledge of health insurance claims."
    )

    source = (
        "Data Scientist\n"
        "Required Qualifications:\n"
        + statement
    )

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["health insurance claims"],
                [statement],
            )
        ]
    )

    result = verify(profile, source)

    assert result.profile == profile

    assert result.status == "ok"

    assert result.repairs == ()


def test_communication_requirement_is_preserved():

    statement = (
        "Strong communication skills."
    )

    source = (
        "Data Scientist\n"
        "Required Qualifications:\n"
        + statement
    )

    profile = make_profile(
        other_qualifications=[
            make_qualification(
                statement,
                level="required",
            )
        ]
    )

    result = verify(profile, source)

    assert result.profile == profile

    assert result.excluded_items == 0


def test_responsibilities_are_not_removed():

    statement = (
        "Develop data pipelines using Python."
    )

    source = (
        "Data Scientist\n"
        "Responsibilities:\n"
        + statement
    )

    profile = make_profile(
        responsibilities=[
            {
                "value": statement,
                "evidence": statement,
            }
        ]
    )

    result = verify(profile, source)

    assert result.profile == profile

    assert result.status == "ok"


# ==================================================
# 4. AMBIGUOUS CONTENT
# ==================================================


def test_mixed_section_evidence_requires_review():

    statement = "Health insurance experience."

    source = """
Data Scientist

Required Qualifications:
Health insurance experience.

Benefits:
Health insurance experience.
"""

    profile = make_profile(
        other_qualifications=[
            make_qualification(statement)
        ]
    )

    result = verify(profile, source)

    assert len(
        result.profile.other_qualifications
    ) == 1

    assert result.status == "review_required"

    assert any(
        issue.code
        == "ambiguous_qualification_context"
        for issue in result.issues
    )


def test_possible_requirement_in_benefits_is_preserved():

    statement = (
        "Employees must work 30 hours per week."
    )

    source = (
        "Data Scientist\n"
        "Benefits:\n"
        + statement
    )

    profile = make_profile(
        other_qualifications=[
            make_qualification(statement)
        ]
    )

    result = verify(profile, source)

    assert len(
        result.profile.other_qualifications
    ) == 1

    assert result.status == "review_required"

    assert result.excluded_items == 0


# ==================================================
# 5. SOURCE VERIFICATION SAFEGUARDS
# ==================================================


def test_fabricated_benefit_is_not_silent_removal():

    source = """
Data Scientist

Benefits:
Health insurance.
"""

    profile = make_profile(
        other_qualifications=[
            make_qualification(
                "Unlimited paid vacation."
            )
        ]
    )

    result = verify(profile, source)

    assert result.status == "review_required"

    assert result.profile.other_qualifications == []

    assert any(
        issue.code == "evidence_not_found"
        for issue in result.issues
    )

    assert not any(
        repair.code
        == "unrelated_qualification_removed"
        for repair in result.repairs
    )


def test_profile_without_remaining_content_requires_review():

    statement = "Health insurance."

    source = (
        "Data Scientist\n"
        "Benefits:\n"
        + statement
    )

    profile = make_profile(
        other_qualifications=[
            make_qualification(statement)
        ]
    )

    result = verify(profile, source)

    assert result.checked_items == 1

    assert result.retained_items == 0

    assert result.excluded_items == 1

    assert result.status == "review_required"

    assert any(
        issue.code == "no_supported_content"
        for issue in result.issues
    )


# ==================================================
# 6. FULL PIPELINE VERIFICATION
# ==================================================


def test_previous_repairs_and_filtering_work_together():

    source = """
Data Scientist

Preferred Qualifications:
Docker and cloud platforms.

Required Qualifications:
0-2 years of relevant experience.
Master's degree in Data Science or a related field.

Benefits:
Health insurance and paid time off.
"""

    profile = make_profile(
        skill_requirements=[
            make_skill(
                ["Docker", "cloud platforms"],
                ["Docker and cloud platforms."],
                relationship="any_of",
                level="required",
            )
        ],
        experience_requirements=[
            {
                "description": (
                    "0-2 years of relevant experience."
                ),
                "minimum_years": 1.0,
                "maximum_years": 2.0,
                "level": "required",
                "evidence": [
                    "0-2 years of relevant experience."
                ],
            }
        ],
        education_requirements=[
            {
                "description": (
                    "Master's degree in Data Science "
                    "or a related field."
                ),
                "degree": "Master's",
                "field_of_study": "Data Science",
                "accepts_equivalent_experience": False,
                "level": "required",
                "evidence": [
                    "Master's degree in Data Science "
                    "or a related field."
                ],
            }
        ],
        other_qualifications=[
            make_qualification(
                "Health insurance and paid time off."
            )
        ],
    )

    original = profile.model_dump()

    result = verify(profile, source)

    skill = result.profile.skill_requirements[0]

    experience = (
        result.profile.experience_requirements[0]
    )

    education = (
        result.profile.education_requirements[0]
    )

    assert skill.level == "preferred"

    assert skill.relationship == "all_of"

    assert experience.minimum_years == 0.0

    assert education.accepts_equivalent_experience is None

    assert result.profile.other_qualifications == []

    assert result.checked_items == 4

    assert result.retained_items == 3

    assert result.excluded_items == 1

    assert result.retention_rate == 0.75

    assert result.status == "ok"

    assert len(result.repairs) == 5

    assert result.eligible_for_matching is False

    assert profile.model_dump() == original