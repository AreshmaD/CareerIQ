from app.ai.resume_schemas import ResumeProfile

from app.ai.resume_verifier import (
    verify_resume_profile,
)


SOURCE = """
Taylor Example
Software Developer

TECHNICAL SKILLS
C++, C#, .NET, JavaScript, SQL

PROJECTS
Shipment Monitoring Service
Developed a C#/.NET service.
Created a C++ utility for testing.
"""


def make_profile():

    return ResumeProfile.model_validate({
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
        "skills": [
            {
                "value": skill,
                "evidence": skill,
            }
            for skill in [
                "C++",
                "C#",
                ".NET",
                "JavaScript",
                "SQL",
            ]
        ],
        "work_experience": [],
        "education": [],
        "projects": [
            {
                "name": "Shipment Monitoring Service",
                "description": None,
                "technologies": [
                    "C#/.NET",
                    "C++",
                ],
                "highlights": [
                    "Developed a C#/.NET service.",
                    "Created a C++ utility for testing.",
                ],
                "url": None,
                "evidence": [
                    "Shipment Monitoring Service"
                ],
            }
        ],
        "certifications": [],
        "languages": [],
    })


# ==============================================
# 1. Reproduce and fix the actual R02 failure
# ==============================================


def test_project_grounding_repairs_actual_failure():

    raw = make_profile()

    original = raw.model_dump()

    result = verify_resume_profile(
        raw,
        SOURCE,
    )

    assert result.status == "ok"

    assert result.eligible_for_matching is True

    assert len(result.profile.projects) == 1

    project = result.profile.projects[0]

    assert project.technologies == [
        "C#",
        ".NET",
        "C++",
    ]

    assert project.evidence == [
        "Shipment Monitoring Service",
        "Developed a C#/.NET service.",
        "Created a C++ utility for testing.",
    ]

    assert result.retention_rate == 1.0

    assert result.issues == ()

    assert len(result.repairs) == 2

    assert {
        repair.code
        for repair in result.repairs
    } == {
        "project_evidence_recovered",
        "combined_technology_normalized",
    }

    # Preserve raw AI output for evaluation.

    assert raw.model_dump() == original


# ==============================================
# 2. Do not repair ambiguous project identities
# ==============================================


def test_ambiguous_project_is_not_repaired():

    source = (
        SOURCE
        + "\nShipment Monitoring Service\n"
        + "Another unrelated statement."
    )

    result = verify_resume_profile(
        make_profile(),
        source,
    )

    assert result.profile.projects == []

    assert result.status == "review_required"

    assert result.repairs == ()


# ==============================================
# 3. Unsupported highlights remain rejected
# ==============================================


def test_fabricated_highlight_is_not_repaired():

    profile = make_profile()

    profile.projects[0].highlights[1] = (
        "Reduced operational costs by 80%."
    )

    result = verify_resume_profile(
        profile,
        SOURCE,
    )

    assert result.profile.projects == []

    assert result.status == "review_required"

    assert result.eligible_for_matching is False

    assert result.repairs == ()


# ==============================================
# 4. Do not recover unrelated employment evidence
# ==============================================


def test_unrelated_section_is_not_used():

    source = SOURCE.replace(
        "PROJECTS",
        "WORK EXPERIENCE",
    )

    result = verify_resume_profile(
        make_profile(),
        source,
    )

    assert result.profile.projects == []

    assert result.status == "review_required"

    assert result.repairs == ()


# ==============================================
# 5. Require independently verified skill names
# ==============================================


def test_combined_technology_requires_known_skills():

    profile = make_profile()

    profile.skills = [
        item
        for item in profile.skills
        if item.value != ".NET"
    ]

    result = verify_resume_profile(
        profile,
        SOURCE,
    )

    assert len(result.profile.projects) == 1

    project = result.profile.projects[0]

    # Evidence can be recovered, but the combined
    # technology should not be split.

    assert project.technologies == [
        "C#/.NET",
        "C++",
    ]

    assert len(result.repairs) == 1

    assert result.repairs[0].code == (
        "project_evidence_recovered"
    )


# ==============================================
# 6. Never repair fabricated original evidence
# ==============================================


def test_fabricated_evidence_prevents_repair():

    profile = make_profile()

    profile.projects[0].evidence.append(
        "Deployed to production on AWS."
    )

    result = verify_resume_profile(
        profile,
        SOURCE,
    )

    assert result.profile.projects == []

    assert result.status == "review_required"

    assert result.repairs == ()

    assert any(
        issue.code == "evidence_not_found"
        for issue in result.issues
    )

def test_missing_project_technologies_are_recovered():

    profile = make_profile()

    profile.projects[0].technologies = []

    original = profile.model_dump()

    result = verify_resume_profile(
        profile,
        SOURCE,
    )

    assert result.status == "ok"

    assert len(result.profile.projects) == 1

    project = result.profile.projects[0]

    assert set(project.technologies) == {
        "C#",
        ".NET",
        "C++",
    }

    assert "JavaScript" not in project.technologies
    assert "SQL" not in project.technologies

    assert any(
        repair.code
        == "missing_technologies_recovered"
        for repair in result.repairs
    )

    assert result.retention_rate == 1.0

    assert result.issues == ()

    assert profile.model_dump() == original

def test_negated_project_technology_not_recovered():

    profile = make_profile()

    profile.projects[0].technologies = []

    profile.projects[0].highlights[1] = (
        "Created a utility without C++."
    )

    source = SOURCE.replace(
        "Created a C++ utility for testing.",
        "Created a utility without C++.",
    )

    result = verify_resume_profile(
        profile,
        source,
    )

    assert len(result.profile.projects) == 1

    project = result.profile.projects[0]

    assert set(project.technologies) == {
        "C#",
        ".NET",
    }

    assert "C++" not in project.technologies

def test_recover_technologies_with_complete_evidence():

    profile = make_profile()

    profile.projects[0].technologies = []

    profile.projects[0].evidence = [
        "Shipment Monitoring Service",
        "Developed a C#/.NET service.",
        "Created a C++ utility for testing.",
    ]

    result = verify_resume_profile(
        profile,
        SOURCE,
    )

    assert result.status == "ok"

    assert len(result.profile.projects) == 1

    assert set(
        result.profile.projects[0].technologies
    ) == {
        "C#",
        ".NET",
        "C++",
    }

    assert len(result.repairs) == 1

    assert result.repairs[0].code == (
        "missing_technologies_recovered"
    )

    