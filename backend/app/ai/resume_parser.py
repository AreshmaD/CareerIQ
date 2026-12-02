import json

from app.ai.ollama_client import OllamaClient

from app.ai.resume_schemas import ResumeProfile

from app.ai.prompts.resume_prompt import (
    build_resume_messages,
)


CONTEXT_SAFETY_MARGIN = 1024


class ResumeParsingError(ValueError):
    """Raised when resume parsing cannot proceed."""

    def __init__(self, code: str, message: str):
        self.code = code

        super().__init__(message)


def estimate_input_budget(
    messages: list[dict[str, str]],
) -> int:
    """
    Conservative context-budget estimate.

    Uses UTF-8 byte length as a proxy for token usage.
    This is not an exact tokenizer measurement.
    """

    payload = {
        "messages": messages,
        "format": ResumeProfile.model_json_schema(),
    }

    serialized = json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return len(
        serialized.encode("utf-8")
    )


def validate_context_budget(
    messages: list[dict[str, str]],
    client: OllamaClient,
) -> None:

    available_budget = (
        client.config.num_ctx
        - client.config.num_predict
        - CONTEXT_SAFETY_MARGIN
    )

    estimated_input = estimate_input_budget(
        messages
    )

    if (
        available_budget <= 0
        or estimated_input > available_budget
    ):
        raise ResumeParsingError(
            "context_budget_exceeded",
            "Resume text exceeds the configured "
            "model context budget.",
        )


def parse_resume(
    normalized_text: str,
    client: OllamaClient | None = None,
) -> ResumeProfile:
    """
    Convert normalized resume text into a
    schema-validated professional profile.

    Does not modify the database.
    Does not verify factual evidence yet.
    """

    if not normalized_text.strip():
        raise ResumeParsingError(
            "empty_resume_text",
            "Resume text cannot be empty.",
        )

    client = client or OllamaClient()

    messages = build_resume_messages(
        normalized_text
    )

    validate_context_budget(
        messages,
        client,
    )

    return client.chat_structured(
        messages=messages,
        schema=ResumeProfile,
    )