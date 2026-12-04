import math

from dataclasses import dataclass
from typing import Literal, Sequence

from app.ai.embedding_client import EmbeddingClient

from app.ai.vector_similarity import cosine_similarity

from app.ai.skill_normalizer import (
    normalize_skill,
    canonical_skill,
)


SKILL_MATCHING_VERSION = "1.0"

DEFAULT_SEMANTIC_THRESHOLD = 0.85


MatchType = Literal[
    "exact",
    "alias",
    "semantic_candidate",
    "no_match",
]


@dataclass(frozen=True)
class SkillMatch:

    required_skill: str

    resume_skill: str | None

    match_type: MatchType

    similarity: float | None

    explanation: str

    @property
    def is_equivalent(self) -> bool:

        return self.match_type in {
            "exact",
            "alias",
        }


def unique_skills(
    skills: Sequence[str],
) -> list[str]:

    if isinstance(skills, str):

        raise ValueError(
            "Provide a sequence of skill names."
        )

    seen = set()
    result = []

    for skill in skills:

        key = normalize_skill(skill)

        if key in seen:
            continue

        seen.add(key)

        result.append(skill.strip())

    return result


# ================================================
# DETERMINISTIC MATCHING
# ================================================

def find_deterministic_match(
    required_skill: str,
    resume_skills: Sequence[str],
) -> SkillMatch | None:

    required_normalized = normalize_skill(
        required_skill
    )

    # Exact matches have first priority.

    for resume_skill in resume_skills:

        if (
            normalize_skill(resume_skill)
            == required_normalized
        ):

            return SkillMatch(
                required_skill=required_skill,
                resume_skill=resume_skill,
                match_type="exact",
                similarity=None,
                explanation=(
                    "The normalized skill names "
                    "are identical."
                ),
            )

    # Check established aliases.

    required_canonical = canonical_skill(
        required_skill
    )

    for resume_skill in resume_skills:

        if (
            canonical_skill(resume_skill)
            == required_canonical
        ):

            return SkillMatch(
                required_skill=required_skill,
                resume_skill=resume_skill,
                match_type="alias",
                similarity=None,
                explanation=(
                    "The skills have an established "
                    "equivalent name."
                ),
            )

    return None


# ================================================
# SEMANTIC MATCHING
# ================================================

def match_skills(
    required_skills: Sequence[str],
    resume_skills: Sequence[str],
    client: EmbeddingClient | None = None,
    semantic_threshold: float = (
        DEFAULT_SEMANTIC_THRESHOLD
    ),
) -> list[SkillMatch]:

    if (
        not math.isfinite(semantic_threshold)
        or not 0 <= semantic_threshold <= 1
    ):

        raise ValueError(
            "Semantic threshold must be "
            "between 0 and 1."
        )

    requirements = unique_skills(
        required_skills
    )

    available = unique_skills(
        resume_skills
    )

    if not requirements:
        return []

    results = {}

    unresolved = []

    # 1. Resolve exact and equivalent skills.

    for index, required_skill in enumerate(
        requirements
    ):

        deterministic = find_deterministic_match(
            required_skill,
            available,
        )

        if deterministic is not None:

            results[index] = deterministic

        else:

            unresolved.append(
                (index, required_skill)
            )

    # 2. Avoid unnecessary embedding requests.

    if not unresolved:

        return [
            results[index]
            for index in range(len(requirements))
        ]

    # 3. Handle resumes without extracted skills.

    if not available:

        for index, required_skill in unresolved:

            results[index] = SkillMatch(
                required_skill=required_skill,
                resume_skill=None,
                match_type="no_match",
                similarity=None,
                explanation=(
                    "No resume skills are available "
                    "for comparison."
                ),
            )

        return [
            results[index]
            for index in range(len(requirements))
        ]

    # 4. Generate embeddings in one batch.
    # Use the same task for both sides.

    embedding_client = (
        client
        if client is not None
        else EmbeddingClient()
    )

    texts = available + [
        skill
        for _, skill in unresolved
    ]

    vectors = embedding_client.embed_batch(
        texts,
        task="clustering",
    )

    resume_vectors = vectors[
        :len(available)
    ]

    requirement_vectors = vectors[
        len(available):
    ]

    # 5. Find the strongest semantic candidate.

    for (
        index,
        required_skill,
    ), required_vector in zip(
        unresolved,
        requirement_vectors,
        strict=True,
    ):

        best_skill = None
        best_score = -1.0

        for resume_skill, resume_vector in zip(
            available,
            resume_vectors,
            strict=True,
        ):

            score = cosine_similarity(
                required_vector,
                resume_vector,
            )

            if score > best_score or best_skill is None:

                best_score = score

                best_skill = resume_skill

        # Semantic similarity never establishes
        # skill equivalence.

        if best_score >= semantic_threshold:

            results[index] = SkillMatch(
                required_skill=required_skill,
                resume_skill=best_skill,
                match_type="semantic_candidate",
                similarity=best_score,
                explanation=(
                    "A potentially related resume "
                    "skill was identified. "
                    "Similarity does not establish "
                    "skill equivalence."
                ),
            )

        else:

            results[index] = SkillMatch(
                required_skill=required_skill,
                resume_skill=None,
                match_type="no_match",
                similarity=best_score,
                explanation=(
                    "No exact or equivalent skill "
                    "was found, and the strongest "
                    "semantic similarity was below "
                    "the candidate threshold."
                ),
            )

    # 6. Preserve requirement order.

    return [
        results[index]
        for index in range(len(requirements))
    ]