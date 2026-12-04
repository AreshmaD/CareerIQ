import pytest

from app.ai import job_description_pipeline as pipeline

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.ai.job_qualification_deduplication import (
    deduplicate_technical_experience,
)


# ==================================================
# 1. TEST HELPERS
# ==================================================


def make_source(qualifications):

    return (
        "Data Scientist\n"
        "Example Analytics\n\n"
        "About the Role:\n"
        "Develop reliable analytical solutions "
        "that support business decision-making "
        "across multiple departments.\n\n"
        "Required Qualifications:\n"
        f"{qualifications}\n\n"
        "Responsibilities:\n"
        "Develop analytical models and reports."
    )


def make_skill(
    skills,
    evidence,
    relationship="all_of",
):

    return {
        "skills": skills,
        "relationship": relationship,
        "level": "required",
        "evidence": [evidence],
    }


def make_experience(
    evidence,
    minimum_years=None,
    maximum_years=None,
):

    return {
        "description": evidence,
        "minimum_years": minimum_years,
        "maximum_years": maximum_years,
        "level": "required",
        "evidence": [evidence],
    }


def make_profile(
    skills,
    experience,
):

    return JobDescriptionProfile.model_validate({
        "job_title": None,
        "company": None,
        "location": None,
        "employment_type": None,
        "work_arrangement": None,
        "summary": None,

        "responsibilities": [],

        "skill_requirements": skills,

        "experience_requirements": experience,

        "education_requirements": [],
        "certification_requirements": [],
        "other_qualifications": [],
    })


def analyze(
    monkeypatch,
    source,
    skills,
    experience,
):

    raw = make_profile(
        skills,
        experience,
    )

    monkeypatch.setattr(
        pipeline,
        "parse_prepared_job_description",
        lambda prepared, client=None: raw,
    )

    return pipeline.analyze_job_description(
        source
    )


def removal_count(result):

    return sum(
        repair.code
        == "redundant_technical_experience_removed"

        for repair in result.verification.repairs
    )


# ==================================================
# 2. REMOVE REDUNDANT TECHNICAL EXPERIENCE
# ==================================================


@pytest.mark.parametrize(
    "evidence, skills, relationship",
    [
        (
            "Experience with Python and SQL.",
            ["Python", "SQL"],
            "all_of",
        ),
        (
            "Experience with Python or R.",
            ["Python", "R"],
            "any_of",
        ),
        (
            "Experience with Python.",
            ["Python"],
            "single",
        ),
    ],
)
def test_redundant_experience_is_removed(
    monkeypatch,
    evidence,
    skills,
    relationship,
):

    result = analyze(
        monkeypatch,
        make_source(evidence),
        [
            make_skill(
                skills,
                evidence,
                relationship,
            )
        ],
        [
            make_experience(evidence)
        ],
    )

    assert (
        result.verified_profile
        .experience_requirements == []
    )

    assert len(
        result.verified_profile.skill_requirements
    ) == 1

    # The original raw profile remains unchanged.

    assert len(
        result.raw_profile.experience_requirements
    ) == 1

    assert removal_count(result) == 1

    assert not result.requires_review

    assert not result.eligible_for_matching


# ==================================================
# 3. PRESERVE EXPERIENCE DURATION
# ==================================================


def test_explicit_duration_is_preserved(
    monkeypatch,
):

    evidence = (
        "At least 2 years of experience with Python."
    )

    result = analyze(
        monkeypatch,
        make_source(evidence),
        [
            make_skill(
                ["Python"],
                evidence,
                relationship="single",
            )
        ],
        [
            make_experience(
                evidence,
                minimum_years=2.0,
            )
        ],
    )

    experience = (
        result.verified_profile
        .experience_requirements
    )

    assert len(experience) == 1

    assert experience[0].minimum_years == 2.0

    assert removal_count(result) == 0


# ==================================================
# 4. PRESERVE INDEPENDENT PROFESSIONAL EXPERIENCE
# ==================================================


def test_independent_experience_is_preserved(
    monkeypatch,
):

    skill_evidence = (
        "Experience with Python and SQL."
    )

    experience_evidence = (
        "Experience leading engineering teams."
    )

    result = analyze(
        monkeypatch,
        make_source(
            skill_evidence
            + "\n"
            + experience_evidence
        ),
        [
            make_skill(
                ["Python", "SQL"],
                skill_evidence,
            )
        ],
        [
            make_experience(
                experience_evidence
            )
        ],
    )

    assert len(
        result.verified_profile
        .experience_requirements
    ) == 1

    assert removal_count(result) == 0


# ==================================================
# 5. PRESERVE INCOMPLETE TECHNICAL COVERAGE
# ==================================================


def test_incomplete_skill_coverage_preserves_experience(
    monkeypatch,
):

    evidence = (
        "Experience with Python and SQL."
    )

    result = analyze(
        monkeypatch,
        make_source(evidence),
        [
            make_skill(
                ["Python"],
                evidence,
                relationship="single",
            )
        ],
        [
            make_experience(evidence)
        ],
    )

    assert len(
        result.verified_profile
        .experience_requirements
    ) == 1

    assert removal_count(result) == 0


# ==================================================
# 6. PRESERVE ADDITIONAL PROFESSIONAL CONTEXT
# ==================================================


def test_additional_context_is_preserved(
    monkeypatch,
):

    evidence = (
        "Experience with Python and SQL "
        "in healthcare analytics."
    )

    result = analyze(
        monkeypatch,
        make_source(evidence),
        [
            make_skill(
                ["Python", "SQL"],
                evidence,
            )
        ],
        [
            make_experience(evidence)
        ],
    )

    assert len(
        result.verified_profile
        .experience_requirements
    ) == 1

    assert removal_count(result) == 0


# ==================================================
# 7. PRESERVE AMBIGUITY WARNINGS
# ==================================================


def test_mixed_relationship_warning_is_preserved(
    monkeypatch,
):

    evidence = (
        "Experience with Python and SQL or R."
    )

    result = analyze(
        monkeypatch,
        make_source(evidence),
        [
            make_skill(
                ["Python", "SQL", "R"],
                evidence,
                relationship="any_of",
            )
        ],
        [
            make_experience(evidence)
        ],
    )

    assert (
        result.verified_profile
        .experience_requirements == []
    )

    assert removal_count(result) == 1

    assert result.requires_review

    assert not (
        result.verification.passes_verification_gate
    )

    assert not result.eligible_for_matching

    assert any(
        issue.code == "mixed_skill_relationships"

        for issue in result.verification.issues
    )


# ==================================================
# 8. DEDUPLICATION IS IDEMPOTENT
# ==================================================


def test_repeated_deduplication_changes_nothing(
    monkeypatch,
):

    evidence = (
        "Experience with Python and SQL."
    )

    result = analyze(
        monkeypatch,
        make_source(evidence),
        [
            make_skill(
                ["Python", "SQL"],
                evidence,
            )
        ],
        [
            make_experience(evidence)
        ],
    )

    repeated = deduplicate_technical_experience(
        result.verification,
        result.prepared,
    )

    assert repeated == result.verification

    assert removal_count(result) == 1


# ==================================================
# 9. PIPELINE VERSION
# ==================================================


def test_pipeline_version_updated():

    assert (
        pipeline.JOB_DESCRIPTION_PIPELINE_VERSION
        == "1.5"
    )