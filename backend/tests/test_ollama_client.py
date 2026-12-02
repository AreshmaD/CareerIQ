import json

import httpx
import pytest

from pydantic import BaseModel, ConfigDict

from app.ai.config import OllamaConfig

from app.ai.ollama_client import (
    OllamaClient,
    OllamaError,
)


class SkillResult(BaseModel):
    model_config = ConfigDict(
        extra="forbid"
    )

    skills: list[str]


MESSAGES = [
    {
        "role": "user",
        "content": (
            "Extract skills from: Python and SQL"
        ),
    }
]


def make_client(handler):
    return OllamaClient(
        config=OllamaConfig(
            model="qwen2.5:7b",
        ),
        transport=httpx.MockTransport(
            handler
        ),
    )


def make_response(content):
    return {
        "done": True,
        "done_reason": "stop",
        "message": {
            "role": "assistant",
            "content": content,
        },
    }


def test_structured_generation():

    def handler(request):
        payload = json.loads(
            request.content
        )

        assert request.method == "POST"

        assert str(request.url) == (
            "http://127.0.0.1:11434/api/chat"
        )

        assert payload["model"] == (
            "qwen2.5:7b"
        )

        assert payload["stream"] is False

        assert payload["format"] == (
            SkillResult.model_json_schema()
        )

        assert payload["options"]["temperature"] == 0

        assert "tools" not in payload

        return httpx.Response(
            200,
            json=make_response(
                '{"skills": ["Python", "SQL"]}'
            ),
        )

    client = make_client(handler)

    result = client.chat_structured(
        MESSAGES,
        SkillResult,
    )

    assert isinstance(result, SkillResult)

    assert result.skills == [
        "Python",
        "SQL",
    ]


@pytest.mark.parametrize(
    "exception_type, expected_code",
    [
        (
            httpx.ConnectError,
            "ollama_unavailable",
        ),
        (
            httpx.ReadTimeout,
            "ollama_timeout",
        ),
    ],
)
def test_connection_failures(
    exception_type,
    expected_code,
):

    def handler(request):
        raise exception_type(
            "Simulated connection failure",
            request=request,
        )

    client = make_client(handler)

    with pytest.raises(OllamaError) as error:
        client.chat_structured(
            MESSAGES,
            SkillResult,
        )

    assert error.value.code == expected_code


def test_model_not_found():

    def handler(request):
        return httpx.Response(
            404,
            json={"error": "Model not found"},
        )

    client = make_client(handler)

    with pytest.raises(OllamaError) as error:
        client.chat_structured(
            MESSAGES,
            SkillResult,
        )

    assert error.value.code == "model_not_found"


@pytest.mark.parametrize(
    "response_data, expected_code",
    [
        (
            [],
            "invalid_ollama_response",
        ),
        (
            {
                "done": False,
            },
            "incomplete_response",
        ),
        (
            {
                "done": True,
                "done_reason": "length",
            },
            "incomplete_response",
        ),
        (
            make_response("Not JSON"),
            "invalid_structured_output",
        ),
        (
            make_response(
                '{"skills": 123}'
            ),
            "invalid_structured_output",
        ),
        (
            make_response(
                '{"skills": [], "unexpected": true}'
            ),
            "invalid_structured_output",
        ),
    ],
)
def test_invalid_model_responses(
    response_data,
    expected_code,
):

    def handler(request):
        return httpx.Response(
            200,
            json=response_data,
        )

    client = make_client(handler)

    with pytest.raises(OllamaError) as error:
        client.chat_structured(
            MESSAGES,
            SkillResult,
        )

    assert error.value.code == expected_code


def test_unsupported_model_is_rejected():

    with pytest.raises(
        ValueError,
        match="Unsupported local Ollama model",
    ):
        OllamaConfig(
            model="unapproved-model"
        )