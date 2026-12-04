import unicodedata


SKILL_NORMALIZATION_VERSION = "1.0"


def normalize_skill(skill: str) -> str:

    if not isinstance(skill, str):
        raise ValueError("Skill must be a string.")

    normalized = unicodedata.normalize(
        "NFC",
        skill,
    )

    normalized = " ".join(
        normalized.casefold().split()
    )

    if not normalized:
        raise ValueError("Skill cannot be empty.")

    return normalized


# Only include established equivalent names.
# Related technologies must not be treated
# as aliases.

SKILL_ALIAS_GROUPS = {
    "machine learning": (
        "ml",
    ),

    "artificial intelligence": (
        "ai",
    ),

    "natural language processing": (
        "nlp",
    ),

    "large language models": (
        "llm",
        "llms",
        "large language model",
    ),

    "retrieval augmented generation": (
        "rag",
        "retrieval-augmented generation",
    ),

    "postgresql": (
        "postgres",
        "postgre sql",
    ),

    "javascript": (
        "js",
    ),

    "typescript": (
        "ts",
    ),

    "amazon web services": (
        "aws",
    ),

    "google cloud platform": (
        "gcp",
    ),

    "microsoft azure": (
        "azure",
    ),

    "kubernetes": (
        "k8s",
    ),

    "scikit-learn": (
        "sklearn",
        "scikit learn",
    ),

    "tensorflow": (
        "tensor flow",
    ),

    "pytorch": (
        "py torch",
    ),

    "fastapi": (
        "fast api",
    ),

    "react": (
        "react.js",
        "reactjs",
    ),

    "node.js": (
        "nodejs",
        "node js",
    ),

    "apache spark": (
        "spark",
    ),

    "continuous integration": (
        "ci",
    ),

    "machine learning operations": (
        "mlops",
        "ml ops",
    ),

    "structured query language": (
        "sql",
    ),

    "object-oriented programming": (
        "oop",
        "object oriented programming",
    ),

    "extract transform load": (
        "etl",
        "extract, transform, load",
    ),

    "extract load transform": (
        "elt",
        "extract, load, transform",
    ),
}


def build_alias_index() -> dict[str, str]:

    index = {}

    for canonical, aliases in (
        SKILL_ALIAS_GROUPS.items()
    ):

        normalized_canonical = normalize_skill(
            canonical
        )

        for name in (canonical, *aliases):

            key = normalize_skill(name)

            existing = index.get(key)

            if (
                existing is not None
                and existing != normalized_canonical
            ):

                raise ValueError(
                    f"Conflicting skill alias: {name}"
                )

            index[key] = normalized_canonical

    return index


ALIAS_INDEX = build_alias_index()


def canonical_skill(skill: str) -> str:

    normalized = normalize_skill(skill)

    return ALIAS_INDEX.get(
        normalized,
        normalized,
    )


def skills_are_equivalent(
    first: str,
    second: str,
) -> bool:

    return (
        canonical_skill(first)
        == canonical_skill(second)
    )