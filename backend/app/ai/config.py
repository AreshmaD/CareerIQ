import os

from dataclasses import dataclass, field


LOCAL_MODELS = frozenset({
    "qwen2.5:7b",
    "qwen3:8b",
    "gpt-oss:20b",
})


@dataclass(frozen=True)
class OllamaConfig:
    model: str = field(
        default_factory=lambda: os.getenv(
            "CAREERIQ_OLLAMA_MODEL",
            "qwen2.5:7b",
        )
    )

    base_url: str = field(
        default="http://127.0.0.1:11434",
        init=False,
    )

    temperature: float = 0.0

    num_ctx: int = 16384

    num_predict: int = 4096

    connect_timeout: float = 5.0

    read_timeout: float = 180.0

    def __post_init__(self):
        if self.model not in LOCAL_MODELS:
            raise ValueError(
                "Unsupported local Ollama model."
            )

def get_job_description_config() -> OllamaConfig:
    return OllamaConfig(
        num_ctx=32768,
        num_predict=8192,
        read_timeout=300.0,
    )