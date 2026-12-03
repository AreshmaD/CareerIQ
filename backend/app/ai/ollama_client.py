import logging

from typing import TypeVar

import httpx

from pydantic import BaseModel, ValidationError

from app.ai.config import OllamaConfig


logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class OllamaError(RuntimeError):
    """Raised when local model inference fails."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


class OllamaClient:

    def __init__(
        self,
        config: OllamaConfig | None = None,
        transport: httpx.BaseTransport | None = None,
    ):
        self.config = config or OllamaConfig()
        self.transport = transport

    def chat_structured(
        self,
        messages: list[dict[str, str]],
        schema: type[T],
    ) -> T:

        payload = {
            "model": self.config.model,

            "messages": messages,

            "stream": False,

            "format": schema.model_json_schema(),

            "options": {
                "temperature": self.config.temperature,
                "num_ctx": self.config.num_ctx,
                "num_predict": self.config.num_predict,
            },

            "keep_alive": "5m",
        }

        # Reduce unnecessary reasoning for structured extraction.
        if self.config.model == "gpt-oss:20b":
            payload["think"] = "low"

        timeout = httpx.Timeout(
            self.config.read_timeout,
            connect=self.config.connect_timeout,
        )

        try:
            with httpx.Client(
                base_url=self.config.base_url,
                timeout=timeout,
                trust_env=False,
                follow_redirects=False,
                transport=self.transport,
            ) as client:

                response = client.post(
                    "/api/chat",
                    json=payload,
                )

                response.raise_for_status()

        except httpx.TimeoutException as exc:
            raise OllamaError(
                "ollama_timeout",
                "Local model inference timed out.",
            ) from exc

        except httpx.ConnectError as exc:
            raise OllamaError(
                "ollama_unavailable",
                "Unable to connect to local Ollama.",
            ) from exc

        except httpx.HTTPStatusError as exc:
            logger.warning(
                "Ollama HTTP error: %s",
                exc.response.status_code,
            )

            if exc.response.status_code == 404:
                raise OllamaError(
                    "model_not_found",
                    "The configured model is unavailable.",
                ) from exc

            raise OllamaError(
                "ollama_http_error",
                "Local model request failed.",
            ) from exc

        except httpx.RequestError as exc:
            raise OllamaError(
                "ollama_request_failed",
                "Unable to complete the model request.",
            ) from exc

        try:
            data = response.json()

            if not isinstance(data, dict):
                raise ValueError(
                    "Invalid response envelope."
                )

            if (
                data.get("done") is not True
                or data.get("done_reason") != "stop"
            ):
                logger.warning(
                    "Incomplete Ollama response: "
                    "model=%s, done=%s, done_reason=%s, "
                    "prompt_eval_count=%s, eval_count=%s, "
                    "num_ctx=%s, num_predict=%s",
                    self.config.model,
                    data.get("done"),
                    data.get("done_reason"),
                    data.get("prompt_eval_count"),
                    data.get("eval_count"),
                    self.config.num_ctx,
                    self.config.num_predict,
                )

                raise OllamaError(
                    "incomplete_response",
                    "Model generation did not finish normally.",
                )

            content = data["message"]["content"]

            if not isinstance(content, str):
                raise ValueError(
                    "Invalid message content."
                )

            if not content.strip():
                raise ValueError(
                    "Empty model response."
                )

        except OllamaError:
            raise

        except (ValueError, KeyError, TypeError) as exc:
            raise OllamaError(
                "invalid_ollama_response",
                "The model returned an invalid response.",
            ) from exc

        try:
            return schema.model_validate_json(
                content,
                strict=True,
            )

        except ValidationError as exc:
            raise OllamaError(
                "invalid_structured_output",
                "Model output failed schema validation.",
            ) from exc