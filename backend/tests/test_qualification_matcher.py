from types import SimpleNamespace

import pytest

from app.ai.skill_matcher import SkillMatch

from app.ai.qualification_matcher import (
    evaluate_skill_relationship,
    evaluate_qualifications,
)


def make_match(match_type, skill="Python"):

    return SkillMatch(
        required_skill=skill,

        resume_skill=(
            None
            if match_type == "no_match"
            else skill
        ),

        match_type=match_type,

        similarity=(
            0.91
            if match_type == "semantic_candidate"
            else None
        ),

        explanation="Test match.",
    )


@pytest.mark.parametrize(
    "relationship,match_types,expected",
    [
        (
            "single",
            ["exact"],
            "satisfied",
        ),
        (
            "single",
            ["alias"],
            "satisfied",
        ),
        (
            "single",
            ["semantic_candidate"],
            "uncertain",
        ),
        (
            "single",
            ["no_match"],
            "not_evidenced",
        ),
        (
            "all_of",
            ["exact", "alias"],
            "satisfied",
        ),
        (
            "all_of",
            ["exact", "no_match"],
            "not_evidenced",
        ),
        (
            "all_of",
            ["exact", "semantic_candidate"],
            "uncertain",
        ),
        (
            "all_of",
            ["semantic_candidate", "no_match"],
            "not_evidenced",
        ),
        (
            "any_of",
            ["exact", "no_match"],
            "satisfied",
        ),
        (
            "any_of",
            ["alias", "semantic_candidate"],
            "satisfied",
        ),
        (
            "any_of",
            ["semantic_candidate", "no_match"],
            "uncertain",
        ),
        (
            "any_of",
            ["no_match", "no_match"],
            "not_evidenced",
        ),
        (
            "unspecified",
            ["exact", "exact"],
            "uncertain",
        ),
        (
            "single",
            ["exact", "exact"],
            "uncertain",
        ),
        (
            "all_of",
            ["exact"],
            "uncertain",
        ),
        (
            "any_of",
            ["exact"],
            "uncertain",
        ),
        (
            "single",
            [],
            "uncertain",
        ),
    ],
)
def test_skill_relationships(
    relationship,
    match_types,
    expected,
):

    matches = tuple(
        make_match(match_type)
        for match_type in match_types
    )

    status, explanation = (
        evaluate_skill_relationship(
            relationship,
            matches,
        )
    )

    assert status == expected

    assert explanation


# ================================================
# PROFILE FIXTURES
# ================================================

class ExampleRecord:

    def __init__(self, **values):

        self.values = values

        for key, value in values.items():

            setattr(self, key, value)

    def model_dump(self, **kwargs):

        return dict(self.values)


class NoEmbeddingClient:

    def embed_batch(self, *args, **kwargs):

        raise AssertionError(
            "Embedding call was not expected."
        )


def make_resume():

    return SimpleNamespace(
        skills=[
            SimpleNamespace(
                value="Python",
                evidence="Programming: Python",
            ),

            SimpleNamespace(
                value="SQL",
                evidence="Database skills: SQL",
            ),

            SimpleNamespace(
                value="Machine Learning",
                evidence="Machine Learning projects",
            ),
        ],

        work_experience=[],

        education=[
            ExampleRecord(
                degree="Master of Science",
                field_of_study="Data Science",
                evidence=[
                    "Master of Science in Data Science"
                ],
            ),
        ],

        certifications=[
            ExampleRecord(
                name="Example Certification",
                issuer="Example Organization",
                evidence=[
                    "Example Certification"
                ],
            ),
        ],
    )


def make_job(**overrides):

    values = {
        "skill_requirements": [],
        "experience_requirements": [],
        "education_requirements": [],
        "certification_requirements": [],
        "other_qualifications": [],
    }

    values.update(overrides)

    return SimpleNamespace(**values)


def make_skill_requirement(
    skills,
    relationship,
    level="required",
):

    return SimpleNamespace(
        skills=skills,
        relationship=relationship,
        level=level,
        evidence=["Example job qualification"],
    )


# ================================================
# STRUCTURED PROFILE TESTS
# ================================================

def test_required_and_preferred_groups():

    job = make_job(
        skill_requirements=[
            make_skill_requirement(
                ["Python", "SQL"],
                "all_of",
                "required",
            ),

            make_skill_requirement(
                ["ML"],
                "single",
                "preferred",
            ),

            make_skill_requirement(
                ["Python"],
                "single",
                "unspecified",
            ),
        ]
    )

    result = evaluate_qualifications(
        make_resume(),
        job,
        client=NoEmbeddingClient(),
    )

    assert len(result.skill_groups) == 3

    assert len(result.required_skill_groups) == 1

    assert len(result.preferred_skill_groups) == 1

    assert len(result.unspecified_skill_groups) == 1

    assert all(
        group.status == "satisfied"
        for group in result.skill_groups
    )


def test_preserve_resume_and_job_evidence():

    job = make_job(
        skill_requirements=[
            make_skill_requirement(
                ["Python"],
                "single",
            ),
        ]
    )

    result = evaluate_qualifications(
        make_resume(),
        job,
        client=NoEmbeddingClient(),
    )

    group = result.skill_groups[0]

    assert group.resume_evidence == (
        ("Python", "Programming: Python"),
    )

    assert group.job_evidence == (
        "Example job qualification",
    )


def test_duplicate_group_requires_review():

    job = make_job(
        skill_requirements=[
            make_skill_requirement(
                ["Python", "python"],
                "all_of",
            ),
        ]
    )

    result = evaluate_qualifications(
        make_resume(),
        job,
        client=NoEmbeddingClient(),
    )

    assert (
        result.skill_groups[0].status
        == "uncertain"
    )


def test_experience_not_inferred_from_skills():

    job = make_job(
        experience_requirements=[
            ExampleRecord(
                description="Three years of Python",
                minimum_years=3,
                level="required",
            ),
        ]
    )

    result = evaluate_qualifications(
        make_resume(),
        job,
        client=NoEmbeddingClient(),
    )

    experience = result.other_requirements[0]

    assert experience.category == "experience"

    assert experience.status == "uncertain"

    assert (
        experience.requirement["minimum_years"]
        == 3
    )


def test_education_evidence_identified():

    job = make_job(
        education_requirements=[
            ExampleRecord(
                degree="Master of Science",
                field_of_study="Data Science",
                level="preferred",
            ),
        ]
    )

    result = evaluate_qualifications(
        make_resume(),
        job,
        client=NoEmbeddingClient(),
    )

    education = result.other_requirements[0]

    assert education.category == "education"

    assert len(education.candidate_evidence) == 1

    assert education.status == "uncertain"


def test_certification_evidence_identified():

    job = make_job(
        certification_requirements=[
            ExampleRecord(
                name="Example Certification",
                issuer="Example Organization",
                level="required",
            ),
        ]
    )

    result = evaluate_qualifications(
        make_resume(),
        job,
        client=NoEmbeddingClient(),
    )

    certification = result.other_requirements[0]

    assert (
        certification.category == "certification"
    )

    assert len(
        certification.candidate_evidence
    ) == 1

    assert certification.status == "uncertain"


def test_empty_job_requirements():

    result = evaluate_qualifications(
        make_resume(),
        make_job(),
        client=NoEmbeddingClient(),
    )

    assert result.skill_groups == ()

    assert result.other_requirements == ()


def test_unspecified_relationship_not_assumed():

    job = make_job(
        skill_requirements=[
            make_skill_requirement(
                ["Python", "SQL"],
                "unspecified",
            ),
        ]
    )

    result = evaluate_qualifications(
        make_resume(),
        job,
        client=NoEmbeddingClient(),
    )

    assert (
        result.skill_groups[0].status
        == "uncertain"
    )