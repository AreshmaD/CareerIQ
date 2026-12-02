import pytest

from pydantic import ValidationError

from app.ai.resume_schemas import (
    ResumeProfile,
    RESUME_SCHEMA_VERSION,
)


def make_empty_profile():
    return {
        "contact": {
            "full_name": None,
            "email": None,
            "phone": None,
            "location": None,
            "linkedin": None,
            "github": None,
            "portfolio": None,
        },
        "headline": None,
        "summary": None,
        "skills": [],
        "work_experience": [],
        "education": [],
        "projects": [],
        "certifications": [],
        "languages": [],
    }


def make_valid_profile():
    profile = make_empty_profile()

    profile["contact"]["full_name"] = {
        "value": "Jordan Example",
        "evidence": "Jordan Example",
    }

    profile["headline"] = {
        "value": "Data Analyst",
        "evidence": "Data Analyst",
    }

    profile["skills"] = [
        {
            "value": "Python",
            "evidence": "Technical Skills: Python, SQL",
        },
        {
            "value": "SQL",
            "evidence": "Technical Skills: Python, SQL",
        },
    ]

    profile["work_experience"] = [
        {
            "employer": "Example Analytics",
            "job_title": "Data Analyst Intern",
            "location": None,
            "start_date": "June 2025",
            "end_date": "Present",
            "highlights": [
                "Developed retail dashboards"
            ],
            "technologies": ["Python", "SQL"],
            "evidence": [
                "Data Analyst Intern at Example Analytics",
                "June 2025 - Present",
                "Developed retail dashboards using Python and SQL",
            ],
        }
    ]

    profile["education"] = [
        {
            "institution": "Example University",
            "degree": "Master of Science",
            "field_of_study": "Data Science",
            "start_date": None,
            "end_date": "May 2026",
            "gpa": None,
            "evidence": [
                "Master of Science in Data Science",
                "Example University, May 2026",
            ],
        }
    ]

    profile["projects"] = [
        {
            "name": "Retail Analytics Dashboard",
            "description": (
                "Analyzed retail transaction data"
            ),
            "technologies": ["Python", "Tableau"],
            "highlights": [],
            "url": None,
            "evidence": [
                "Retail Analytics Dashboard",
                "Analyzed retail transaction data",
                "Technologies: Python, Tableau",
            ],
        }
    ]

    profile["certifications"] = [
        {
            "name": "Example Analytics Certificate",
            "issuer": "Example Academy",
            "issue_date": "2025",
            "expiration_date": None,
            "credential_url": None,
            "evidence": [
                "Example Analytics Certificate",
                "Example Academy, 2025",
            ],
        }
    ]

    return profile


def test_valid_resume_profile():
    profile = ResumeProfile.model_validate(
        make_valid_profile()
    )

    assert profile.contact.full_name.value == (
        "Jordan Example"
    )

    assert profile.headline.value == "Data Analyst"

    assert len(profile.skills) == 2

    assert profile.skills[0].value == "Python"

    assert profile.work_experience[0].employer == (
        "Example Analytics"
    )

    assert profile.education[0].field_of_study == (
        "Data Science"
    )

    assert len(profile.projects) == 1

    assert len(profile.certifications) == 1

def test_empty_resume_profile():
    profile = ResumeProfile.model_validate(
        make_empty_profile()
    )

    assert profile.contact.full_name is None

    assert profile.contact.email is None

    assert profile.headline is None

    assert profile.summary is None

    assert profile.skills == []

    assert profile.work_experience == []

    assert profile.education == []

def test_resume_profile_json_roundtrip():
    original = ResumeProfile.model_validate(
        make_valid_profile()
    )

    serialized = original.model_dump_json()

    restored = ResumeProfile.model_validate_json(
        serialized,
        strict=True,
    )

    assert restored == original

def test_missing_required_field():
    data = make_valid_profile()

    del data["skills"]

    with pytest.raises(ValidationError):
        ResumeProfile.model_validate(data)

def test_unexpected_profile_field():
    data = make_valid_profile()

    data["confidence_score"] = 0.98

    with pytest.raises(ValidationError):
        ResumeProfile.model_validate(data)


def test_unexpected_nested_field():
    data = make_valid_profile()

    data["skills"][0]["proficiency"] = "Expert"

    with pytest.raises(ValidationError):
        ResumeProfile.model_validate(data)

def test_work_experience_requires_identity():
    data = make_valid_profile()

    data["work_experience"][0]["employer"] = None

    data["work_experience"][0]["job_title"] = None

    with pytest.raises(ValidationError):
        ResumeProfile.model_validate(data)


def test_education_requires_identity():
    data = make_valid_profile()

    education = data["education"][0]

    education["institution"] = None

    education["degree"] = None

    education["field_of_study"] = None

    with pytest.raises(ValidationError):
        ResumeProfile.model_validate(data)

@pytest.mark.parametrize(
    "path, invalid_value",
    [
        (
            ("skills",),
            "Python, SQL",
        ),
        (
            ("skills", 0, "value"),
            123,
        ),
        (
            ("skills", 0, "evidence"),
            "   ",
        ),
        (
            ("work_experience", 0, "evidence"),
            [],
        ),
        (
            ("work_experience", 0, "start_date"),
            2025,
        ),
        (
            ("certifications", 0, "name"),
            "",
        ),
        (
            ("skills",),
            [
                {
                    "value": "Python",
                    "evidence": "Python",
                }
            ] * 151,
        ),
    ],
)
def test_invalid_resume_values(
    path,
    invalid_value,
):
    data = make_valid_profile()

    target = data

    for key in path[:-1]:
        target = target[key]

    target[path[-1]] = invalid_value

    with pytest.raises(ValidationError):
        ResumeProfile.model_validate(data)

def test_resume_profile_json_schema():
    schema = ResumeProfile.model_json_schema()

    assert schema["type"] == "object"

    assert schema["additionalProperties"] is False

    assert "contact" in schema["properties"]

    assert "skills" in schema["properties"]

    assert "work_experience" in schema["properties"]

    assert "education" in schema["properties"]

    assert "projects" in schema["properties"]

    assert "certifications" in schema["properties"]

    assert "languages" in schema["properties"]

    assert RESUME_SCHEMA_VERSION == "1.0"

