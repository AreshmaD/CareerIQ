import pytest

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.ai import job_description_pipeline as pipeline


# ==================================================
# 1. TEST HELPERS
# ==================================================


def make_source(qualification_lines):

    return (
        "Data Analyst\n"
        "Example Business Insights\n\n"
        "About the Role:\n"
        "Support business reporting and help "
        "internal stakeholders understand "
        "operational performance through "
        "reliable data analysis.\n\n"
        "Qualifications:\n"
        f"{qualification_lines}\n\n"
        "Responsibilities:\n"
        "Prepare reports and present findings."
    )


def make_skill(
    skill,
    evidence,
    level="unspecified",
):

    return {
        "skills": [skill],
        "relationship": "single",
        "level": level,
        "evidence": [evidence],
    }


def make_profile(requirements):

    return JobDescriptionProfile.model_validate({
        "job_title": None,
        "company": None,
        "location": None,
        "employment_type": None,
        "work_arrangement": None,
        "summary": None,

        "responsibilities": [],

        "skill_requirements": requirements,

        "experience_requirements": [],
        "education_requirements": [],
        "certification_requirements": [],
        "other_qualifications": [],
    })


def analyze(
    monkeypatch,
    source,
    requirements,
):

    raw = make_profile(requirements)

    monkeypatch.setattr(
        pipeline,
        "parse_prepared_job_description",
        lambda prepared, client=None: raw,
    )

    return pipeline.analyze_job_description(
        source
    )


# ==================================================
# 2. RECONSTRUCT AND / OR GROUPS
# ==================================================


@pytest.mark.parametrize(
    "connector, expected_relationship",
    [
        ("and", "all_of"),
        ("or", "any_of"),
    ],
)
def test_split_group_is_reconstructed(
    monkeypatch,
    connector,
    expected_relationship,
):

    evidence = (
        f"Experience with Excel {connector} SQL."
    )

    result = analyze(
        monkeypatch,
        make_source(evidence),
        [
            make_skill(
                "Excel",
                evidence,
                level="required",
            ),
            make_skill(
                "SQL",
                evidence,
                level="required",
            ),
        ],
    )

    groups = (
        result.verified_profile.skill_requirements
    )

    assert len(groups) == 1

    assert groups[0].skills == [
        "Excel",
        "SQL",
    ]

    assert (
        groups[0].relationship
        == expected_relationship
    )

    assert groups[0].level == "unspecified"

    assert len(
        result.raw_profile.skill_requirements
    ) == 2

    assert any(
        repair.code
        == "split_skill_group_reconstructed"

        for repair in result.verification.repairs
    )

    assert not result.requires_review

    assert not result.eligible_for_matching

    assert result.pipeline_version == "1.5"


# ==================================================
# 3. PRESERVE ORIGINAL SOURCE ORDER
# ==================================================


def test_reconstructed_group_uses_source_order(
    monkeypatch,
):

    evidence = "Experience with Excel and SQL."

    result = analyze(
        monkeypatch,
        make_source(evidence),
        [
            make_skill("SQL", evidence),
            make_skill("Excel", evidence),
        ],
    )

    groups = (
        result.verified_profile.skill_requirements
    )

    assert groups[0].skills == [
        "Excel",
        "SQL",
    ]


# ==================================================
# 4. DO NOT MERGE INDEPENDENT REQUIREMENTS
# ==================================================


def test_separate_evidence_is_not_merged(
    monkeypatch,
):

    first = "Experience with Excel."
    second = "Experience with SQL."

    result = analyze(
        monkeypatch,
        make_source(
            first + "\n" + second
        ),
        [
            make_skill("Excel", first),
            make_skill("SQL", second),
        ],
    )

    assert len(
        result.verified_profile.skill_requirements
    ) == 2

    assert not any(
        repair.code
        == "split_skill_group_reconstructed"

        for repair in result.verification.repairs
    )


# ==================================================
# 5. AMBIGUOUS OR INCOMPLETE SHARED EVIDENCE
# ==================================================


def test_mixed_incomplete_group_requires_review(
    monkeypatch,
):

    evidence = (
        "Experience with Python and SQL or R."
    )

    result = analyze(
        monkeypatch,
        make_source(evidence),
        [
            make_skill("Python", evidence),
            make_skill("SQL", evidence),
        ],
    )

    assert result.requires_review

    assert not (
        result.verification.passes_verification_gate
    )

    assert len(
        result.verified_profile.skill_requirements
    ) == 2

    assert any(
        issue.code
        == "shared_skill_evidence_requires_review"

        for issue in result.verification.issues
    )


def test_repeated_source_line_requires_review(
    monkeypatch,
):

    evidence = "Experience with Excel and SQL."

    result = analyze(
        monkeypatch,
        make_source(
            evidence + "\n" + evidence
        ),
        [
            make_skill("Excel", evidence),
            make_skill("SQL", evidence),
        ],
    )

    assert result.requires_review

    assert len(
        result.verified_profile.skill_requirements
    ) == 2


# ==================================================
# 6. PRESERVE ALREADY CORRECT GROUPS
# ==================================================


def test_correct_group_is_preserved(
    monkeypatch,
):

    evidence = "Experience with Excel and SQL."

    result = analyze(
        monkeypatch,
        make_source(evidence),
        [
            {
                "skills": ["Excel", "SQL"],
                "relationship": "all_of",
                "level": "unspecified",
                "evidence": [evidence],
            }
        ],
    )

    groups = (
        result.verified_profile.skill_requirements
    )

    assert len(groups) == 1

    assert groups[0].relationship == "all_of"

    assert not result.requires_review

    assert not any(
        repair.code
        == "split_skill_group_reconstructed"

        for repair in result.verification.repairs
    )

@pytest.mark.parametrize(
    "connector",
    ["and", "or"],
)
def test_incomplete_singleton_requires_review(
    monkeypatch,
    connector,
):

    evidence = (
        f"Experience with Java {connector} PostgreSQL."
    )

    result = analyze(
        monkeypatch,
        make_source(evidence),
        [
            make_skill(
                "Java",
                evidence,
            )
        ],
    )

    assert result.requires_review

    assert not (
        result.verification.passes_verification_gate
    )

    assert not result.eligible_for_matching

    assert any(
        issue.code == "incomplete_skill_group"
        for issue in result.verification.issues
    )

    # Do not automatically invent missing skills.
    assert (
        result.verified_profile.skill_requirements[0].skills
        == ["Java"]
    )


def test_complete_singleton_passes(
    monkeypatch,
):

    evidence = "Experience with Java."

    result = analyze(
        monkeypatch,
        make_source(evidence),
        [
            make_skill(
                "Java",
                evidence,
            )
        ],
    )

    assert not result.requires_review

    assert result.verification.passes_verification_gate

    assert not any(
        issue.code == "incomplete_skill_group"
        for issue in result.verification.issues
    )