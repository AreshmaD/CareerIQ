import re

from dataclasses import dataclass
from typing import Callable

from app.ai.resume_schemas import ResumeProject


@dataclass(frozen=True)
class GroundingRepair:
    path: str
    code: str
    message: str


def repair_project_record(
    project: ResumeProject,
    source_text: str,
    verified_skills: set[str],
    path: str,
    normalize: Callable[[str], str],
    evidence_exists: Callable[[str, str], bool],
    claim_exists: Callable[[str, str], bool],
) -> tuple[ResumeProject, tuple[GroundingRepair, ...]]:
    """
    Conservatively repair project evidence,
    combined technology names and missing technologies.

    Never modify the original AI-generated record.
    """

    repairs = []

    local_project_lines: list[str] = []

    evidence = list(project.evidence)

    technologies = list(project.technologies)

    # Never repair fabricated original evidence.

    if not all(
        evidence_exists(quote, source_text)
        for quote in evidence
    ):
        return project, ()

    # ==============================================
    # 1. Recover missing project highlight evidence
    # ==============================================

    lines = [
        line.strip()
        for line in source_text.splitlines()
    ]

    normalized_name = normalize(project.name)

    title_positions = [
        index
        for index, line in enumerate(lines)
        if normalize(line) == normalized_name
    ]

    title_is_cited = any(
        normalize(quote) == normalized_name
        for quote in evidence
    )

    if (
        len(title_positions) == 1
        and title_is_cited
        and project.highlights
    ):
        title_index = title_positions[0]

        previous_lines = [
            line
            for line in lines[:title_index]
            if line
        ]

        valid_section = (
            bool(previous_lines)
            and normalize(previous_lines[-1])
            in {
                "projects",
                "personal projects",
                "academic projects",
                "technical projects",
            }
        )

        following_lines = lines[
            title_index + 1:
            title_index + 1 + len(project.highlights)
        ]

        exact_highlight_match = (
            len(following_lines)
            == len(project.highlights)
            and all(
                normalize(highlight)
                == normalize(source_line)
                for highlight, source_line in zip(
                    project.highlights,
                    following_lines,
                )
            )
        )

        if valid_section and exact_highlight_match:

            local_project_lines = following_lines

            additional_evidence = [
                source_line
                for source_line in following_lines
                if not any(
                    claim_exists(source_line, quote)
                    for quote in evidence
                )
            ]

            if (
                additional_evidence
                and len(evidence)
                + len(additional_evidence) <= 10
                and all(
                    len(line) <= 1200
                    for line in additional_evidence
                )
            ):
                evidence.extend(
                    additional_evidence
                )

                repairs.append(
                    GroundingRepair(
                        path=f"{path}.evidence",
                        code="project_evidence_recovered",
                        message=(
                            "Recovered exact highlight "
                            "evidence from the local "
                            "project section."
                        ),
                    )
                )

    # ==============================================
    # 2. Normalize combined technology names
    # ==============================================

    known_skills = {
        normalize(skill)
        for skill in verified_skills
    }

    normalized_technologies = []

    technology_repairs = []

    for technology in technologies:

        parts = [
            part.strip()
            for part in technology.split("/")
        ]

        can_split = (
            len(parts) > 1
            and all(parts)
            and all(
                normalize(part) in known_skills
                for part in parts
            )
            and any(
                claim_exists(technology, quote)
                and all(
                    claim_exists(part, quote)
                    for part in parts
                )
                for quote in evidence
            )
        )

        if can_split:

            normalized_technologies.extend(parts)

            technology_repairs.append(
                GroundingRepair(
                    path=f"{path}.technologies",
                    code="combined_technology_normalized",
                    message=(
                        "Separated explicitly supported "
                        "technology names."
                    ),
                )
            )

        else:
            normalized_technologies.append(
                technology
            )

    if technology_repairs:

        unique_technologies = []

        seen = set()

        for technology in normalized_technologies:

            key = normalize(technology)

            if key not in seen:

                unique_technologies.append(
                    technology
                )

                seen.add(key)

        if len(unique_technologies) <= 50:

            technologies = unique_technologies

            repairs.extend(
                technology_repairs
            )

    # ==============================================
    # 3. Recover missing project technologies
    # ==============================================

    if (
        not technologies
        and local_project_lines
        and all(
            any(
                claim_exists(line, quote)
                for quote in evidence
            )
            for line in local_project_lines
        )
    ):

        recovered_technologies = []

        seen = set()

        for line in local_project_lines:

            # Avoid recovering technologies from
            # obvious negation or future intentions.

            if re.search(
                r"\b(?:no|not|never|without|"
                r"lack|lacks|lacked|lacking|"
                r"planned|planning|learning|"
                r"required|instead)\b",
                normalize(line),
            ):
                continue

            for skill in sorted(
                verified_skills,
                key=normalize,
            ):

                key = normalize(skill)

                if key in seen:
                    continue

                if not claim_exists(skill, line):
                    continue

                if not any(
                    claim_exists(skill, quote)
                    for quote in evidence
                ):
                    continue

                recovered_technologies.append(
                    skill
                )

                seen.add(key)

        if (
            recovered_technologies
            and len(recovered_technologies) <= 50
        ):

            technologies = recovered_technologies

            repairs.append(
                GroundingRepair(
                    path=f"{path}.technologies",
                    code="missing_technologies_recovered",
                    message=(
                        "Recovered missing technologies "
                        "from grounded project highlights "
                        "and verified candidate skills."
                    ),
                )
            )

    # ==============================================
    # 4. Return a new, schema-validated record
    # ==============================================

    if not repairs:
        return project, ()

    data = project.model_dump()

    data["evidence"] = evidence

    data["technologies"] = technologies

    repaired_project = ResumeProject.model_validate(
        data
    )

    return repaired_project, tuple(repairs)