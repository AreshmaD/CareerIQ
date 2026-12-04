import pytest

from app.ai.skill_normalizer import (
    normalize_skill,
    canonical_skill,
    skills_are_equivalent,
)


def test_normalize_case():

    assert normalize_skill("PYTHON") == "python"


def test_normalize_whitespace():

    assert normalize_skill(
        "  Machine    Learning  "
    ) == "machine learning"


def test_preserve_special_characters():

    assert normalize_skill("C++") == "c++"

    assert normalize_skill("C#") == "c#"

    assert normalize_skill(".NET") == ".net"


@pytest.mark.parametrize(
    "first,second",
    [
        ("ML", "Machine Learning"),
        ("Postgres", "PostgreSQL"),
        ("AWS", "Amazon Web Services"),
        ("K8s", "Kubernetes"),
        ("sklearn", "scikit-learn"),
        ("React.js", "React"),
        ("RAG", "Retrieval-Augmented Generation"),
    ],
)
def test_equivalent_skills(first, second):

    assert skills_are_equivalent(
        first,
        second,
    )


@pytest.mark.parametrize(
    "first,second",
    [
        ("Java", "JavaScript"),
        ("C", "C++"),
        ("C++", "C#"),
        ("AWS", "Azure"),
        ("Docker", "Kubernetes"),
        ("SQL", "MySQL"),
        ("Python", "PySpark"),
        ("ETL", "ELT"),
    ],
)
def test_different_skills(first, second):

    assert not skills_are_equivalent(
        first,
        second,
    )


def test_unknown_skill_preserved():

    assert canonical_skill(
        "Custom Analytics Framework"
    ) == "custom analytics framework"


@pytest.mark.parametrize(
    "value",
    ["", "   ", None, 123],
)
def test_invalid_skill_rejected(value):

    with pytest.raises(ValueError):

        normalize_skill(value)