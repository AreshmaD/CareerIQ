import json
import math

from typing import Literal, Sequence

from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


DEFAULT_EMBEDDING_MODEL = "nomic-embed-text:v1.5"

EMBEDDING_VERSION = "1.0"

EmbeddingTask = Literal[
    "search_document",
    "search_query",
    "clustering",
]


class EmbeddingError(RuntimeError):
    """Raised when embedding generation fails."""


class EmbeddingClient:

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        timeout: float = 120.0,
    ):

        self.base_url = base_url.rstrip("/")
        self.model = DEFAULT_EMBEDDING_MODEL
        self.timeout = timeout

    # =============================================
    # PREPARE INPUT
    # =============================================

    def prepare_text(
        self,
        text: str,
        task: EmbeddingTask,
    ) -> str:

        if task not in {
            "search_document",
            "search_query",
            "clustering",
        }:
            raise ValueError(
                "Unsupported embedding task."
            )

        if not isinstance(text, str):
            raise ValueError(
                "Embedding input must be text."
            )

        normalized = " ".join(text.split())

        if not normalized:
            raise ValueError(
                "Embedding input cannot be empty."
            )

        return f"{task}: {normalized}"

    # =============================================
    # SEND LOCAL API REQUEST
    # =============================================

    def _post_json(self, payload: dict) -> dict:

        request = Request(
            url=f"{self.base_url}/api/embed",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:

            with urlopen(
                request,
                timeout=self.timeout,
            ) as response:

                result = json.loads(
                    response.read()
                )

        except HTTPError as exc:

            raise EmbeddingError(
                f"Ollama returned HTTP {exc.code}. "
                f"Check model installation and input length."
            ) from exc

        except (URLError, TimeoutError, OSError) as exc:

            raise EmbeddingError(
                "Unable to connect to Ollama."
            ) from exc

        except (ValueError, UnicodeError) as exc:

            raise EmbeddingError(
                "Ollama returned an invalid JSON response."
            ) from exc

        if not isinstance(result, dict):

            raise EmbeddingError(
                "Unexpected embedding response."
            )

        return result

    # =============================================
    # VALIDATE EMBEDDING RESPONSE
    # =============================================

    def _validate_embeddings(
        self,
        response: dict,
        expected_count: int,
    ) -> list[list[float]]:

        embeddings = response.get("embeddings")

        if not isinstance(embeddings, list):

            raise EmbeddingError(
                "Embedding response is missing vectors."
            )

        if len(embeddings) != expected_count:

            raise EmbeddingError(
                "Unexpected number of embedding vectors."
            )

        validated = []

        dimension = None

        for vector in embeddings:

            if not isinstance(vector, list) or not vector:

                raise EmbeddingError(
                    "Empty or invalid embedding vector."
                )

            if not all(
                type(value) in (int, float)
                and math.isfinite(value)
                for value in vector
            ):

                raise EmbeddingError(
                    "Embedding contains invalid values."
                )

            if dimension is None:
                dimension = len(vector)

            elif len(vector) != dimension:

                raise EmbeddingError(
                    "Inconsistent embedding dimensions."
                )

            cleaned = [
                float(value)
                for value in vector
            ]

            if not any(cleaned):

                raise EmbeddingError(
                    "Embedding is a zero vector."
                )

            validated.append(cleaned)

        return validated

    # =============================================
    # GENERATE BATCH EMBEDDINGS
    # =============================================

    def embed_batch(
        self,
        texts: Sequence[str],
        task: EmbeddingTask = "search_document",
    ) -> list[list[float]]:

        if isinstance(texts, str) or not texts:

            raise ValueError(
                "Provide a non-empty sequence of texts."
            )

        prepared = [
            self.prepare_text(text, task)
            for text in texts
        ]

        payload = {
            "model": self.model,
            "input": prepared,
            "truncate": False,
        }

        response = self._post_json(payload)

        return self._validate_embeddings(
            response,
            expected_count=len(prepared),
        )

    # =============================================
    # GENERATE SINGLE EMBEDDING
    # =============================================

    def embed(
        self,
        text: str,
        task: EmbeddingTask = "search_document",
    ) -> list[float]:

        return self.embed_batch(
            [text],
            task=task,
        )[0]