import json

from app.ai.config import OllamaConfig

from app.ai.ollama_client import OllamaClient

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.ai.prompts.job_description_prompt import (
    build_job_description_messages,
)

from app.services.job_description_preprocessing import (
    PreparedJobDescription,
    SourceFormat,
    prepare_job_description,
)


CONTEXT_SAFETY_MARGIN = 1024


class JobDescriptionParsingError(ValueError):

    def __init__(
        self,
        code: str,
        message: str,
    ):
        self.code = code
        super().__init__(message)


# ==================================================
# 1. CONTEXT BUDGET VALIDATION
# ==================================================


def estimate_input_budget(
    messages: list[dict[str, str]],
) -> int:

    payload = {
        "messages": messages,
        "format": (
            JobDescriptionProfile.model_json_schema()
        ),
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
        raise JobDescriptionParsingError(
            "context_budget_exceeded",
            (
                "Job description exceeds the "
                "conservative model context budget."
            ),
        )


# ==================================================
# 2. MINIMUM PROFILE CONTENT VALIDATION
# ==================================================


def validate_profile_content(
    profile: JobDescriptionProfile,
) -> None:

    data = profile.model_dump()

    has_content = any(
        value is not None and value != []
        for value in data.values()
    )

    if not has_content:
        raise JobDescriptionParsingError(
            "empty_extracted_profile",
            (
                "The model returned an entirely empty "
                "job description profile."
            ),
        )


# ==================================================
# 3. PARSE A PREPARED JOB DESCRIPTION
# ==================================================


def parse_prepared_job_description(
    prepared: PreparedJobDescription,
    client: OllamaClient | None = None,
) -> JobDescriptionProfile:

    if not prepared.normalized_text.strip():
        raise JobDescriptionParsingError(
            "empty_job_description",
            "Job description contains no usable text.",
        )

    if client is None:
        client = OllamaClient(
            config=OllamaConfig(
                num_ctx=32768,
                num_predict=8192,
                read_timeout=300.0,
            )
        )

    messages = build_job_description_messages(
        prepared
    )

    validate_context_budget(
        messages,
        client,
    )

    profile = client.chat_structured(
        messages=messages,
        schema=JobDescriptionProfile,
    )

    validate_profile_content(profile)

    return profile


# ==================================================
# 4. END-TO-END PREPROCESSING AND EXTRACTION
# ==================================================


def parse_job_description(
    raw_text: str,
    source_format: SourceFormat = "text",
    client: OllamaClient | None = None,
) -> JobDescriptionProfile:

    prepared = prepare_job_description(
        raw_text,
        source_format=source_format,
    )

    return parse_prepared_job_description(
        prepared,
        client=client,
    )