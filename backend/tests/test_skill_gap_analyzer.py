from app.ai.skill_matcher import SkillMatch

from app.ai.qualification_matcher import (
    QualificationResult,
    SkillGroupResult,
    ManualQualificationResult,
)

from app.ai.skill_gap_analyzer import (
    analyze_skill_gaps_report,
)


def make_match(
    skill,
    match_type="no_match",
    resume_skill=None,
):

    return SkillMatch(
        required_skill=skill,

        resume_skill=resume_skill,

        match_type=match_type,

        similarity=(
            0.91
            if match_type == "semantic_candidate"
            else None
        ),

        explanation="Example match.",
    )


def make_group(
    skills,
    status="not_evidenced",
    level="required",
    relationship="single",
    matches=None,
):

    return SkillGroupResult(
        skills=tuple(skills),

        relationship=relationship,

        level=level,

        status=status,

        matches=(
            tuple(matches)
            if matches is not None
            else tuple(
                make_match(skill)
                for skill in skills
            )
        ),

        job_evidence=(
            "Example job qualification.",
        ),

        resume_evidence=(),

        explanation="Example qualification.",
    )


def make_result(*groups, other=()):

    return QualificationResult(
        skill_groups=tuple(groups),
        other_requirements=tuple(other),
    )


def test_required_gap_is_high_priority():

    result = analyze_skill_gaps_report(
        make_result(
            make_group(["Kubernetes"])
        )
    )

    assert result.high_priority_count == 1

    assert result.gaps[0].priority == "high"

    assert result.gaps[0].not_evidenced_skills == (
        "Kubernetes",
    )


def test_preferred_gap_is_medium_priority():

    result = analyze_skill_gaps_report(
        make_result(
            make_group(
                ["Docker"],
                level="preferred",
            )
        )
    )

    assert result.medium_priority_count == 1


def test_unspecified_gap_is_informational():

    result = analyze_skill_gaps_report(
        make_result(
            make_group(
                ["Azure"],
                level="unspecified",
            )
        )
    )

    assert result.informational_count == 1

    assert result.high_priority_count == 0


def test_satisfied_skill_has_no_gap():

    result = analyze_skill_gaps_report(
        make_result(
            make_group(
                ["Python"],
                status="satisfied",
                matches=[
                    make_match(
                        "Python",
                        "exact",
                        "Python",
                    )
                ],
            )
        )
    )

    assert result.gaps == ()


def test_satisfied_or_group_has_no_gap():

    result = analyze_skill_gaps_report(
        make_result(
            make_group(
                ["PyTorch", "TensorFlow"],

                status="satisfied",

                relationship="any_of",

                matches=[
                    make_match(
                        "PyTorch",
                        "exact",
                        "PyTorch",
                    ),

                    make_match("TensorFlow"),
                ],
            )
        )
    )

    assert result.gaps == ()


def test_missing_or_group_recommends_one_alternative():

    result = analyze_skill_gaps_report(
        make_result(
            make_group(
                ["PyTorch", "TensorFlow"],
                relationship="any_of",
            )
        )
    )

    assert len(result.gaps) == 1

    assert "at least one" in (
        result.gaps[0].recommended_action
    )


def test_partial_and_group_preserves_missing_skill():

    result = analyze_skill_gaps_report(
        make_result(
            make_group(
                ["Python", "SQL"],

                relationship="all_of",

                matches=[
                    make_match(
                        "Python",
                        "exact",
                        "Python",
                    ),

                    make_match("SQL"),
                ],
            )
        )
    )

    assert result.gaps[0].not_evidenced_skills == (
        "SQL",
    )


def test_semantic_candidate_requires_review():

    result = analyze_skill_gaps_report(
        make_result(
            make_group(
                ["Azure"],

                status="uncertain",

                matches=[
                    make_match(
                        "Azure",
                        "semantic_candidate",
                        "AWS",
                    )
                ],
            )
        )
    )

    assert result.review_count == 1

    assert result.high_priority_count == 0

    assert len(
        result.gaps[0].semantic_candidates
    ) == 1


def test_duplicate_alias_groups_are_combined():

    result = analyze_skill_gaps_report(
        make_result(
            make_group(["ML"]),

            make_group(["Machine Learning"]),
        )
    )

    assert len(result.gaps) == 1


def test_conflicting_levels_are_informational():

    result = analyze_skill_gaps_report(
        make_result(
            make_group(["Python"]),

            make_group(
                ["Python"],
                level="preferred",
            ),
        )
    )

    assert len(result.gaps) == 1

    assert result.gaps[0].level == "unspecified"

    assert result.informational_count == 1


def test_experience_requires_evidence_review():

    experience = ManualQualificationResult(
        category="experience",

        level="required",

        status="uncertain",

        requirement={
            "description": (
                "Three years of Python experience"
            ),

            "minimum_years": 3,
        },

        candidate_evidence=(),

        explanation="Duration is uncertain.",
    )

    result = analyze_skill_gaps_report(
        make_result(other=(experience,))
    )

    assert result.review_count == 1

    assert result.gaps[0].category == "experience"


def test_gap_priority_order():

    result = analyze_skill_gaps_report(
        make_result(
            make_group(
                ["Docker"],
                level="preferred",
            ),

            make_group(
                ["AWS"],
                level="unspecified",
            ),

            make_group(["Python"]),

            make_group(
                ["SQL"],
                status="uncertain",
            ),
        )
    )

    assert [
        gap.priority
        for gap in result.gaps
    ] == [
        "high",
        "review",
        "medium",
        "informational",
    ]


def test_empty_qualification_result():

    result = analyze_skill_gaps_report(
        make_result()
    )

    assert result.gaps == ()

    assert result.high_priority_count == 0

    assert result.review_count == 0


def test_duplicate_aliases_inside_group_require_review():

    result = analyze_skill_gaps_report(
        make_result(
            make_group(
                ["ML", "Machine Learning"],
                status="satisfied",
                relationship="all_of",
            )
        )
    )

    assert result.review_count == 1