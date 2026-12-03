import pytest

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.ai.job_description_verifier import (
    claim_exists,
    evidence_exists,
    verify_job_description_evidence,
)


# ==================================================
# 1. TEST DATA
# ==================================================


SOURCE = """
Associate Data Scientist
Example Health Analytics
Minnesota
Full-time | Hybrid

Responsibilities:
Build predictive machine learning models.
Develop data pipelines using Python and SQL.

Required Qualifications:
Python and SQL programming experience.
0-2 years of relevant experience.
Master's degree in Data Science or a related field.

Preferred Qualifications:
Experience with FastAPI or Flask.
Familiarity with Docker and cloud platforms.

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


def make_skill_requirement(
    skills,
    evidence,
    relationship="single",
    level="required",
):

    return {
        "skills": skills,
        "relationship": relationship,
        "level": level,
        "evidence": evidence,
    }


# ==================================================
# 2. VALID SOURCE EVIDENCE
# ==================================================


def test_valid_profile_is_retained():

    profile = make_profile(
        job_title={
            "value": "Associate Data Scientist",
            "evidence": "Associate Data Scientist",
        },
        company={
            "value": "Example Health Analytics",
            "evidence": "Example Health Analytics",
        },
        skill_requirements=[
            make_skill_requirement(
                skills=["Python", "SQL"],
                evidence=[
                    "Python and SQL programming experience."
                ],
                relationship="all_of",
            )
        ],
    )

    result = verify_job_description_evidence(
        profile,
        SOURCE,
    )

    assert result.profile == profile

    assert result.status == "ok"

    assert result.checked_items == 3

    assert result.retained_items == 3

    assert result.retention_rate == 1.0

    assert result.issues == ()

    assert result.repairs == ()

    assert result.eligible_for_matching is False


# ==================================================
# 3. QUOTATION NORMALIZATION
# ==================================================


def test_extra_quotation_marks_are_repaired():

    profile = make_profile(
        job_title={
            "value": "Associate Data Scientist",
            "evidence": '"Associate Data Scientist"',
        }
    )

    original = profile.model_dump()

    result = verify_job_description_evidence(
        profile,
        SOURCE,
    )

    assert result.status == "ok"

    assert result.profile.job_title.evidence == (
        "Associate Data Scientist"
    )

    assert len(result.repairs) == 1

    assert result.repairs[0].code == (
        "quotation_normalized"
    )

    # Raw model output must remain unchanged.

    assert profile.model_dump() == original


def test_curly_quotes_and_whitespace():

    assert evidence_exists(
        "“Python and SQL”",
        "Python\nand SQL",
    )


def test_case_insensitive_matching():

    assert claim_exists(
        "python",
        "Experience with Python.",
    )


def test_quoted_grouped_description_is_repaired():

    profile = make_profile(
        experience_requirements=[
            {
                "description": (
                    '"0-2 years of relevant experience."'
                ),
                "minimum_years": 0.0,
                "maximum_years": 2.0,
                "level": "required",
                "evidence": [
                    '"0-2 years of relevant experience."'
                ],
            }
        ]
    )

    result = verify_job_description_evidence(
        profile,
        SOURCE,
    )

    assert result.status == "ok"

    requirement = (
        result.profile.experience_requirements[0]
    )

    assert requirement.description == (
        "0-2 years of relevant experience."
    )

    assert len(result.repairs) == 2


# ==================================================
# 4. UNSUPPORTED INFORMATION
# ==================================================


def test_fabricated_evidence_is_rejected():

    profile = make_profile(
        job_title={
            "value": "Associate Data Scientist",
            "evidence": '"Senior AI Architect"',
        }
    )

    result = verify_job_description_evidence(
        profile,
        SOURCE,
    )

    assert result.profile.job_title is None

    assert result.status == "review_required"

    assert any(
        issue.code == "evidence_not_found"
        for issue in result.issues
    )

    assert result.repairs == ()


def test_claim_must_match_its_own_evidence():

    profile = make_profile(
        job_title={
            "value": "Associate Data Scientist",
            "evidence": "Example Health Analytics",
        }
    )

    result = verify_job_description_evidence(
        profile,
        SOURCE,
    )

    assert result.profile.job_title is None

    assert any(
        issue.code == "claim_not_supported"
        for issue in result.issues
    )


def test_unsupported_responsibility_is_removed():

    profile = make_profile(
        responsibilities=[
            {
                "value": (
                    "Build predictive machine learning models."
                ),
                "evidence": (
                    "Build predictive machine learning models."
                ),
            },
            {
                "value": "Manage a team of 20 engineers.",
                "evidence": "Manage a team of 20 engineers.",
            },
        ]
    )

    result = verify_job_description_evidence(
        profile,
        SOURCE,
    )

    assert len(
        result.profile.responsibilities
    ) == 1

    assert result.checked_items == 2

    assert result.retained_items == 1

    assert result.retention_rate == 0.5

    assert result.status == "review_required"


# ==================================================
# 5. TECHNICAL SKILL BOUNDARIES
# ==================================================


@pytest.mark.parametrize(
    "skill, evidence",
    [
        ("Java", "JavaScript"),
        ("C", "C++"),
        ("SQL", "NoSQL"),
        ("NET", ".NET"),
        ("Node", "Node.js"),
    ],
)
def test_partial_technical_matches_are_rejected(
    skill,
    evidence,
):

    assert not claim_exists(
        skill,
        evidence,
    )

    assert not evidence_exists(
        skill,
        evidence,
    )


def test_technical_punctuation_is_preserved():

    source = (
        "Experience with C++, C#/.NET "
        "and CI/CD pipelines."
    )

    for skill in (
        "C++",
        "C#",
        ".NET",
        "CI/CD",
    ):

        assert claim_exists(
            skill,
            source,
        )


# ==================================================
# 6. GROUPED REQUIREMENT VERIFICATION
# ==================================================


def test_group_with_fabricated_evidence_rejected():

    profile = make_profile(
        skill_requirements=[
            make_skill_requirement(
                skills=["Python", "SQL"],
                relationship="all_of",
                evidence=[
                    "Python and SQL programming experience.",
                    "AWS certification required.",
                ],
            )
        ]
    )

    result = verify_job_description_evidence(
        profile,
        SOURCE,
    )

    assert result.profile.skill_requirements == []

    assert result.status == "review_required"


def test_group_with_unsupported_skill_rejected():

    profile = make_profile(
        skill_requirements=[
            make_skill_requirement(
                skills=["Python", "AWS"],
                relationship="all_of",
                evidence=[
                    "Python and SQL programming experience."
                ],
            )
        ]
    )

    result = verify_job_description_evidence(
        profile,
        SOURCE,
    )

    assert result.profile.skill_requirements == []

    assert any(
        issue.path
        == "skill_requirements[0].skills[1]"
        and issue.code
        == "claim_not_supported"
        for issue in result.issues
    )


def test_supported_education_fields():

    profile = make_profile(
        education_requirements=[
            {
                "description": (
                    "Master's degree in Data Science "
                    "or a related field."
                ),
                "degree": "Master's",
                "field_of_study": "Data Science",
                "accepts_equivalent_experience": None,
                "level": "required",
                "evidence": [
                    "Master's degree in Data Science "
                    "or a related field."
                ],
            }
        ]
    )

    result = verify_job_description_evidence(
        profile,
        SOURCE,
    )

    assert result.status == "ok"

    assert len(
        result.profile.education_requirements
    ) == 1


# ==================================================
# 7. EMPTY PROFILES
# ==================================================


def test_empty_profile_requires_review():

    result = verify_job_description_evidence(
        make_profile(),
        SOURCE,
    )

    assert result.status == "review_required"

    assert result.retained_items == 0

    assert result.retention_rate == 0.0

    assert result.eligible_for_matching is False

    assert any(
        issue.code == "no_supported_content"
        for issue in result.issues
    )


def test_empty_source_rejected():

    with pytest.raises(ValueError):

        verify_job_description_evidence(
            make_profile(),
            "",
        )


# ==================================================
# 8. SEMANTIC VERIFICATION BOUNDARY
# ==================================================


def test_source_verification_is_not_semantic_verification():

    profile = make_profile(
        skill_requirements=[
            make_skill_requirement(
                skills=[
                    "Docker",
                    "cloud platforms",
                ],
                relationship="any_of",
                level="preferred",
                evidence=[
                    "Familiarity with Docker and cloud platforms."
                ],
            )
        ]
    )

    result = verify_job_description_evidence(
        profile,
        SOURCE,
    )

    # Source evidence is valid, although the
    # AND/OR relationship is incorrect.

    assert result.status == "ok"

    assert (
        result.profile.skill_requirements[0]
        .relationship
        == "any_of"
    )

    # Semantic verification is not implemented yet.

    assert result.eligible_for_matching is False