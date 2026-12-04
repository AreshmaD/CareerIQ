import pytest

from app.ai.skill_matcher import (
    match_skills,
)


class FakeEmbeddingClient:

    def __init__(self, vectors=None):

        self.vectors = vectors or {}

        self.calls = []

    def embed_batch(
        self,
        texts,
        task="clustering",
    ):

        self.calls.append({
            "texts": list(texts),
            "task": task,
        })

        return [
            self.vectors[text]
            for text in texts
        ]


def test_exact_match():

    client = FakeEmbeddingClient()

    result = match_skills(
        ["Python"],
        ["python"],
        client=client,
    )[0]

    assert result.match_type == "exact"

    assert result.is_equivalent

    assert result.similarity is None

    assert client.calls == []


def test_alias_match():

    client = FakeEmbeddingClient()

    result = match_skills(
        ["PostgreSQL"],
        ["Postgres"],
        client=client,
    )[0]

    assert result.match_type == "alias"

    assert result.resume_skill == "Postgres"

    assert result.is_equivalent

    assert client.calls == []


def test_exact_match_has_priority():

    client = FakeEmbeddingClient()

    result = match_skills(
        ["Machine Learning"],
        ["ML", "Machine Learning"],
        client=client,
    )[0]

    assert result.match_type == "exact"

    assert result.resume_skill == (
        "Machine Learning"
    )


def test_semantic_candidate():

    client = FakeEmbeddingClient({
        "FastAPI": [1.0, 0.0],
        "REST API development": [0.95, 0.1],
    })

    result = match_skills(
        ["REST API development"],
        ["FastAPI"],
        client=client,
    )[0]

    assert result.match_type == (
        "semantic_candidate"
    )

    assert result.resume_skill == "FastAPI"

    assert result.similarity >= 0.85

    assert not result.is_equivalent

    assert len(client.calls) == 1


def test_unrelated_skill():

    client = FakeEmbeddingClient({
        "Python": [1.0, 0.0],
        "Plumbing": [0.0, 1.0],
    })

    result = match_skills(
        ["Plumbing"],
        ["Python"],
        client=client,
    )[0]

    assert result.match_type == "no_match"

    assert result.resume_skill is None

    assert not result.is_equivalent


def test_empty_resume():

    client = FakeEmbeddingClient()

    results = match_skills(
        ["Python", "SQL"],
        [],
        client=client,
    )

    assert len(results) == 2

    assert all(
        item.match_type == "no_match"
        for item in results
    )

    assert client.calls == []


def test_empty_requirements():

    client = FakeEmbeddingClient()

    assert match_skills(
        [],
        ["Python"],
        client=client,
    ) == []

    assert client.calls == []


def test_duplicate_requirements():

    client = FakeEmbeddingClient()

    results = match_skills(
        ["Python", " python ", "PYTHON"],
        ["Python"],
        client=client,
    )

    assert len(results) == 1

    assert results[0].match_type == "exact"


def test_duplicate_resume_skills():

    client = FakeEmbeddingClient({
        "FastAPI": [1.0, 0.0],
        "REST APIs": [0.95, 0.1],
    })

    match_skills(
        ["REST APIs"],
        ["FastAPI", "fastapi", " FASTAPI "],
        client=client,
    )

    assert client.calls[0]["texts"] == [
        "FastAPI",
        "REST APIs",
    ]


def test_batch_embedding_and_result_order():

    client = FakeEmbeddingClient({
        "Python": [0.0, 1.0],
        "FastAPI": [1.0, 0.0],
        "REST APIs": [0.95, 0.1],
        "Plumbing": [-1.0, 0.0],
    })

    results = match_skills(
        ["REST APIs", "Python", "Plumbing"],
        ["Python", "FastAPI"],
        client=client,
    )

    assert [
        item.match_type
        for item in results
    ] == [
        "semantic_candidate",
        "exact",
        "no_match",
    ]

    assert len(client.calls) == 1

    assert client.calls[0]["task"] == (
        "clustering"
    )


def test_high_similarity_does_not_mean_equivalence():

    client = FakeEmbeddingClient({
        "AWS": [1.0, 0.0],
        "Azure": [1.0, 0.0],
    })

    result = match_skills(
        ["Azure"],
        ["AWS"],
        client=client,
    )[0]

    assert result.similarity == pytest.approx(1.0)

    assert result.match_type == (
        "semantic_candidate"
    )

    assert not result.is_equivalent


@pytest.mark.parametrize(
    "threshold",
    [-0.1, 1.1, float("nan")],
)
def test_invalid_threshold(threshold):

    with pytest.raises(ValueError):

        match_skills(
            ["Python"],
            ["Python"],
            semantic_threshold=threshold,
        )