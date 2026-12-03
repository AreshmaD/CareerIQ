import pytest

from pydantic import ValidationError

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
    SkillRequirement,
    ExperienceRequirement,
)


# ==================================================
# TEST FIXTURES
# ==================================================


def make_empty_profile():

    return {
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


def make_valid_profile():

    data = make_empty_profile()

    data["job_title"] = {
        "value": "Associate Data Analyst",
        "evidence": "Associate Data Analyst",
    }

    data["company"] = {
        "value": "Example Analytics",
        "evidence": "Example Analytics",
    }

    data["location"] = {
        "value": "Minneapolis, Minnesota",
        "evidence": "Minneapolis, Minnesota",
    }

    data["employment_type"] = {
        "value": "Full-time",
        "evidence": "Full-time position",
    }

    data["work_arrangement"] = {
        "value": "Hybrid",
        "evidence": "Hybrid work arrangement",
    }

    data["responsibilities"] = [
        {
            "value": "Build reporting dashboards.",
            "evidence": "Build reporting dashboards.",
        }
    ]

    data["skill_requirements"] = [
        {
            "skills": ["Python", "SQL"],
            "relationship": "all_of",
            "level": "required",
            "evidence": [
                "Python and SQL are required."
            ],
        },
        {
            "skills": ["Tableau", "Power BI"],
            "relationship": "any_of",
            "level": "preferred",
            "evidence": [
                "Tableau or Power BI is preferred."
            ],
        },
    ]

    data["experience_requirements"] = [
        {
            "description": (
                "At least 2 years of analytics experience."
            ),
            "minimum_years": 2.0,
            "maximum_years": None,
            "level": "required",
            "evidence": [
                "At least 2 years of analytics experience."
            ],
        }
    ]

    data["education_requirements"] = [
        {
            "description": (
                "Bachelor's degree in Data Science "
                "or equivalent experience."
            ),
            "degree": "Bachelor's degree",
            "field_of_study": "Data Science",
            "accepts_equivalent_experience": True,
            "level": "required",
            "evidence": [
                "Bachelor's degree in Data Science "
                "or equivalent experience."
            ],
        }
    ]

    data["certification_requirements"] = [
        {
            "name": "Example Analytics Certificate",
            "issuer": None,
            "level": "preferred",
            "evidence": [
                "Example Analytics Certificate preferred."
            ],
        }
    ]

    data["other_qualifications"] = [
        {
            "description": (
                "Strong communication skills."
            ),
            "level": "required",
            "evidence": [
                "Strong communication skills."
            ],
        }
    ]

    return data


# ==================================================
# 1. COMPLETE PROFILE VALIDATION
# ==================================================


def test_valid_job_description_profile():

    profile = JobDescriptionProfile.model_validate(
        make_valid_profile()
    )

    assert profile.job_title.value == (
        "Associate Data Analyst"
    )

    assert profile.company.value == (
        "Example Analytics"
    )

    assert len(profile.skill_requirements) == 2

    assert (
        profile.experience_requirements[0].minimum_years
        == 2.0
    )

    assert (
        profile.education_requirements[0]
        .accepts_equivalent_experience
        is True
    )


def test_empty_job_description_profile():

    profile = JobDescriptionProfile.model_validate(
        make_empty_profile()
    )

    assert profile.job_title is None

    assert profile.skill_requirements == []

    assert profile.experience_requirements == []


def test_json_round_trip():

    original = JobDescriptionProfile.model_validate(
        make_valid_profile()
    )

    serialized = original.model_dump_json()

    restored = (
        JobDescriptionProfile.model_validate_json(
            serialized
        )
    )

    assert restored == original


# ==================================================
# 2. STRICT VALIDATION
# ==================================================


def test_missing_required_field_is_rejected():

    data = make_empty_profile()

    del data["skill_requirements"]

    with pytest.raises(ValidationError):

        JobDescriptionProfile.model_validate(
            data
        )


def test_unexpected_field_is_rejected():

    data = make_empty_profile()

    data["confidence_score"] = 0.99

    with pytest.raises(ValidationError):

        JobDescriptionProfile.model_validate(
            data
        )


def test_invalid_requirement_level():

    data = make_valid_profile()

    data["skill_requirements"][0]["level"] = (
        "important"
    )

    with pytest.raises(ValidationError):

        JobDescriptionProfile.model_validate(
            data
        )


# ==================================================
# 3. SKILL RELATIONSHIP VALIDATION
# ==================================================


@pytest.mark.parametrize(
    "skills, relationship",
    [
        (["Python", "SQL"], "single"),
        (["Python"], "all_of"),
        (["Python"], "any_of"),
        ([], "single"),
    ],
)
def test_invalid_skill_groups(
    skills,
    relationship,
):

    with pytest.raises(ValidationError):

        SkillRequirement.model_validate({
            "skills": skills,
            "relationship": relationship,
            "level": "required",
            "evidence": [
                "Example skill requirement."
            ],
        })


def test_duplicate_skills_are_rejected():

    with pytest.raises(ValidationError):

        SkillRequirement.model_validate({
            "skills": [
                "Python",
                "python",
            ],
            "relationship": "all_of",
            "level": "required",
            "evidence": [
                "Python and python."
            ],
        })


def test_technical_skill_punctuation():

    requirement = SkillRequirement.model_validate({
        "skills": [
            "C++",
            "C#",
            ".NET",
        ],
        "relationship": "all_of",
        "level": "required",
        "evidence": [
            "C++, C# and .NET are required."
        ],
    })

    assert requirement.skills == [
        "C++",
        "C#",
        ".NET",
    ]


def test_alternative_skills_are_preserved():

    requirement = SkillRequirement.model_validate({
        "skills": [
            "Python",
            "R",
        ],
        "relationship": "any_of",
        "level": "required",
        "evidence": [
            "Python or R is required."
        ],
    })

    assert requirement.relationship == "any_of"

    assert len(requirement.skills) == 2


# ==================================================
# 4. EXPERIENCE REQUIREMENTS
# ==================================================


@pytest.mark.parametrize(
    "minimum, maximum",
    [
        (-1.0, None),
        (5.0, 2.0),
        ("2", None),
    ],
)
def test_invalid_experience_requirements(
    minimum,
    maximum,
):

    with pytest.raises(ValidationError):

        ExperienceRequirement.model_validate({
            "description": (
                "Analytics experience."
            ),
            "minimum_years": minimum,
            "maximum_years": maximum,
            "level": "required",
            "evidence": [
                "Analytics experience."
            ],
        })


def test_fractional_years_are_supported():

    requirement = (
        ExperienceRequirement.model_validate({
            "description": (
                "At least six months of experience."
            ),
            "minimum_years": 0.5,
            "maximum_years": None,
            "level": "required",
            "evidence": [
                "At least six months of experience."
            ],
        })
    )

    assert requirement.minimum_years == 0.5


# ==================================================
# 5. EVIDENCE VALIDATION
# ==================================================


@pytest.mark.parametrize(
    "evidence",
    [
        [],
        [""],
        ["   "],
    ],
)
def test_missing_evidence_is_rejected(evidence):

    data = make_valid_profile()

    data["skill_requirements"][0]["evidence"] = (
        evidence
    )

    with pytest.raises(ValidationError):

        JobDescriptionProfile.model_validate(
            data
        )


# ==================================================
# 6. STRUCTURED OUTPUT SCHEMA
# ==================================================


def test_json_schema_generation():

    schema = (
        JobDescriptionProfile.model_json_schema()
    )

    assert schema["type"] == "object"

    assert schema["additionalProperties"] is False

    assert "skill_requirements" in (
        schema["properties"]
    )

    assert "experience_requirements" in (
        schema["properties"]
    )

    assert "education_requirements" in (
        schema["properties"]
    )

    assert "skill_requirements" in (
        schema["required"]
    )