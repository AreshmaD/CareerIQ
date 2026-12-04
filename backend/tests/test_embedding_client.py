import pytest

from app.ai.embedding_client import (
    EmbeddingClient,
    EmbeddingError,
    DEFAULT_EMBEDDING_MODEL,
)


def test_prepare_document():

    client = EmbeddingClient()

    assert client.prepare_text(
        "Python   programming",
        "search_document",
    ) == "search_document: Python programming"


def test_prepare_query():

    client = EmbeddingClient()

    assert client.prepare_text(
        "Python experience",
        "search_query",
    ) == "search_query: Python experience"


def test_empty_text_rejected():

    client = EmbeddingClient()

    with pytest.raises(ValueError):
        client.embed("   ")


def test_invalid_task_rejected():

    client = EmbeddingClient()

    with pytest.raises(ValueError):

        client.prepare_text(
            "Python",
            "invalid_task",
        )


def test_empty_batch_rejected():

    client = EmbeddingClient()

    with pytest.raises(ValueError):
        client.embed_batch([])


def test_batch_embedding(monkeypatch):

    client = EmbeddingClient()

    captured = {}

    def mock_post(payload):

        captured.update(payload)

        return {
            "embeddings": [
                [0.1, 0.2, 0.3],
                [0.4, 0.5, 0.6],
            ]
        }

    monkeypatch.setattr(
        client,
        "_post_json",
        mock_post,
    )

    result = client.embed_batch(
        ["Python", "SQL"]
    )

    assert len(result) == 2

    assert captured["model"] == (
        DEFAULT_EMBEDDING_MODEL
    )

    assert captured["input"] == [
        "search_document: Python",
        "search_document: SQL",
    ]

    assert captured["truncate"] is False


def test_single_embedding(monkeypatch):

    client = EmbeddingClient()

    monkeypatch.setattr(
        client,
        "_post_json",
        lambda payload: {
            "embeddings": [
                [0.1, 0.2, 0.3]
            ]
        },
    )

    result = client.embed("Python")

    assert result == [0.1, 0.2, 0.3]


@pytest.mark.parametrize(
    "response",
    [
        {},
        {"embeddings": []},
        {"embeddings": [[]]},
        {"embeddings": [[0, 0]]},
        {"embeddings": [[float("nan")]]},
        {"embeddings": [[float("inf")]]},
        {"embeddings": [["invalid"]]},
        {"embeddings": [[True, False]]},
    ],
)
def test_invalid_response_rejected(
    monkeypatch,
    response,
):

    client = EmbeddingClient()

    monkeypatch.setattr(
        client,
        "_post_json",
        lambda payload: response,
    )

    with pytest.raises(EmbeddingError):
        client.embed("Python")


def test_inconsistent_dimensions(monkeypatch):

    client = EmbeddingClient()

    monkeypatch.setattr(
        client,
        "_post_json",
        lambda payload: {
            "embeddings": [
                [0.1, 0.2],
                [0.3, 0.4, 0.5],
            ]
        },
    )

    with pytest.raises(EmbeddingError):

        client.embed_batch(
            ["Python", "SQL"]
        )