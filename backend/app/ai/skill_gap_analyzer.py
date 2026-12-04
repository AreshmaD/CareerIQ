import json

from dataclasses import dataclass
from typing import Literal

from app.ai.qualification_matcher import (
    QualificationResult,
)

from app.ai.skill_matcher import SkillMatch

from app.ai.skill_normalizer import canonical_skill


SKILL_GAP_ANALYSIS_VERSION = "1.0"


GapPriority = Literal[
    "high",
    "medium",
    "review",
    "informational",
]


PRIORITY_ORDER = {
    "high": 0,
    "review": 1,
    "medium": 2,
    "informational": 3,
}


# ================================================
# RESULT MODELS
# ================================================

@dataclass(frozen=True)
class GapItem:

    category: str

    requirement: str

    level: str

    relationship: str | None

    status: str

    priority: GapPriority

    not_evidenced_skills: tuple[str, ...]

    semantic_candidates: tuple[SkillMatch, ...]

    job_evidence: tuple[str, ...]

    resume_evidence: tuple[tuple[str, str], ...]

    candidate_evidence: tuple[dict, ...]

    recommended_action: str


@dataclass(frozen=True)
class GapReport:

    gaps: tuple[GapItem, ...]

    high_priority_count: int

    medium_priority_count: int

    review_count: int

    informational_count: int

    analysis_version: str = (
        SKILL_GAP_ANALYSIS_VERSION
    )


# ================================================
# PRIORITY CLASSIFICATION
# ================================================

def determine_priority(
    level: str,
    status: str,
) -> GapPriority:

    if level not in {"required", "preferred"}:

        return "informational"

    if status == "uncertain":

        return "review"

    if level == "required":

        return "high"

    return "medium"


# ================================================
# FORMAT REQUIREMENT GROUPS
# ================================================

def format_skill_group(
    skills: tuple[str, ...],
    relationship: str,
) -> str:

    if relationship == "all_of":

        return " AND ".join(skills)

    if relationship == "any_of":

        return " OR ".join(skills)

    if relationship == "single":

        return ", ".join(skills)

    return (
        ", ".join(skills)
        + " (relationship unspecified)"
    )


# ================================================
# SKILL ACTION RECOMMENDATIONS
# ================================================

def recommend_skill_action(
    level: str,
    status: str,
    relationship: str,
    has_candidates: bool,
) -> str:

    if level not in {"required", "preferred"}:

        return (
            "Clarify whether the employer expects "
            "this qualification before prioritizing "
            "additional learning."
        )

    if relationship not in {
        "single",
        "all_of",
        "any_of",
    }:

        return (
            "Review the original job description "
            "to determine which skills are expected."
        )

    if status == "uncertain":

        if has_candidates:

            return (
                "Review the potentially related "
                "resume skills. Identify concrete "
                "project or employment evidence "
                "before claiming equivalence."
            )

        return (
            "Review the original qualification "
            "and available resume evidence."
        )

    if relationship == "any_of":

        return (
            "Identify existing evidence for at "
            "least one acceptable alternative. "
            "If none exists, consider developing "
            "one of the listed skills."
        )

    if relationship == "all_of":

        return (
            "Review the unevidenced skills in "
            "this group. Add genuine supporting "
            "evidence where available or develop "
            "the remaining qualifications."
        )

    return (
        "Check whether you already possess "
        "this skill. If so, document genuine "
        "supporting evidence. Otherwise, consider "
        "targeted learning or a practical project."
    )


# ================================================
# ANALYZE SKILL GROUPS
# ================================================

def analyze_skill_gaps(
    qualifications: QualificationResult,
) -> list[GapItem]:

    grouped = {}

    # Combine duplicate groups using canonical
    # skill names and relationship.

    for group in qualifications.skill_groups:

        key = (
            group.relationship,
            tuple(sorted({
                canonical_skill(skill)
                for skill in group.skills
            })),
        )

        grouped.setdefault(key, []).append(group)

    gaps = []

    for groups in grouped.values():

        group = groups[0]

        levels = {
            item.level
            for item in groups
        }

        statuses = {
            item.status
            for item in groups
        }

        # Mirror the conservative scoring policy
        # when duplicate classifications conflict.

        level = (
            group.level
            if len(levels) == 1
            else "unspecified"
        )

        status = (
            group.status
            if len(statuses) == 1
            else "uncertain"
        )

        # Repeated equivalent aliases cannot
        # establish a valid multi-skill group.

        if any(
            len({
                canonical_skill(skill)
                for skill in item.skills
            }) != len(item.skills)
            for item in groups
        ):

            status = "uncertain"

        # Satisfied OR groups must not create
        # artificial gaps for unused alternatives.

        if status == "satisfied":

            continue

        conflicting_results = len(statuses) > 1

        if conflicting_results:

            missing = ()
            semantic_candidates = ()

        else:

            missing = tuple(
                match.required_skill
                for match in group.matches
                if match.match_type == "no_match"
            )

            semantic_candidates = tuple(
                match
                for match in group.matches
                if match.match_type
                == "semantic_candidate"
            )

        job_evidence = tuple(dict.fromkeys(
            quote
            for item in groups
            for quote in item.job_evidence
        ))

        resume_evidence = tuple(dict.fromkeys(
            evidence
            for item in groups
            for evidence in item.resume_evidence
        ))

        action = recommend_skill_action(
            level=level,
            status=status,
            relationship=group.relationship,
            has_candidates=bool(
                semantic_candidates
            ),
        )

        if conflicting_results:

            action = (
                "Conflicting qualification results "
                "were detected. Review the original "
                "requirement and resume evidence."
            )

        gaps.append(
            GapItem(
                category="skill",

                requirement=format_skill_group(
                    group.skills,
                    group.relationship,
                ),

                level=level,

                relationship=group.relationship,

                status=status,

                priority=determine_priority(
                    level,
                    status,
                ),

                not_evidenced_skills=missing,

                semantic_candidates=(
                    semantic_candidates
                ),

                job_evidence=job_evidence,

                resume_evidence=resume_evidence,

                candidate_evidence=(),

                recommended_action=action,
            )
        )

    return gaps


# ================================================
# NON-SKILL QUALIFICATION RECOMMENDATIONS
# ================================================

def recommend_other_action(
    category: str,
) -> str:

    actions = {

        "experience": (
            "Confirm the duration of relevant "
            "experience using actual employment "
            "or project records. Do not infer "
            "years of experience from skill "
            "presence alone."
        ),

        "education": (
            "Confirm degree completion, field "
            "of study and any equivalent "
            "experience accepted by the employer."
        ),

        "certification": (
            "Confirm the credential name, issuer "
            "and current validity before deciding "
            "whether another certification "
            "is needed."
        ),

        "other": (
            "Review the original qualification "
            "and confirm whether it applies."
        ),
    }

    return actions.get(
        category,
        actions["other"],
    )


# ================================================
# ANALYZE OTHER QUALIFICATIONS
# ================================================

def analyze_other_gaps(
    qualifications: QualificationResult,
) -> list[GapItem]:

    grouped = {}

    for item in qualifications.other_requirements:

        content = {
            key: value
            for key, value
            in item.requirement.items()
            if key not in {"evidence", "level"}
        }

        key = (
            item.category,
            json.dumps(
                content,
                sort_keys=True,
                ensure_ascii=False,
            ),
        )

        grouped.setdefault(key, []).append(item)

    gaps = []

    for items in grouped.values():

        item = items[0]

        levels = {
            entry.level
            for entry in items
        }

        statuses = {
            entry.status
            for entry in items
        }

        level = (
            item.level
            if len(levels) == 1
            else "unspecified"
        )

        status = (
            item.status
            if len(statuses) == 1
            else "uncertain"
        )

        if status == "satisfied":

            continue

        data = item.requirement

        description = (
            data.get("description")
            or data.get("name")
            or data.get("degree")
            or item.category.replace("_", " ").title()
        )

        job_evidence = tuple(dict.fromkeys(
            quote
            for entry in items
            for quote in entry.requirement.get(
                "evidence", []
            )
        ))

        action = recommend_other_action(
            item.category
        )

        gaps.append(
            GapItem(
                category=item.category,

                requirement=description,

                level=level,

                relationship=None,

                status=status,

                priority=determine_priority(
                    level,
                    status,
                ),

                not_evidenced_skills=(),

                semantic_candidates=(),

                job_evidence=job_evidence,

                resume_evidence=(),

                candidate_evidence=(
                    item.candidate_evidence
                ),

                recommended_action=action,
            )
        )

    return gaps


# ================================================
# COMPLETE GAP ANALYSIS
# ================================================

def analyze_skill_gaps_report(
    qualifications: QualificationResult,
) -> GapReport:

    gaps = (
        analyze_skill_gaps(qualifications)
        + analyze_other_gaps(qualifications)
    )

    gaps.sort(
        key=lambda gap: PRIORITY_ORDER[
            gap.priority
        ]
    )

    return GapReport(
        gaps=tuple(gaps),

        high_priority_count=sum(
            gap.priority == "high"
            for gap in gaps
        ),

        medium_priority_count=sum(
            gap.priority == "medium"
            for gap in gaps
        ),

        review_count=sum(
            gap.priority == "review"
            for gap in gaps
        ),

        informational_count=sum(
            gap.priority == "informational"
            for gap in gaps
        ),
    )