import hashlib
import json

from dataclasses import asdict, dataclass

from app.ai.config import OllamaConfig

from app.ai.job_description_schemas import (
    JOB_DESCRIPTION_SCHEMA_VERSION,
)

from app.ai.prompts.job_description_prompt import (
    JOB_DESCRIPTION_PROMPT_VERSION,
)

from app.ai.job_description_verifier import (
    JOB_DESCRIPTION_VERIFICATION_VERSION,
)

from app.ai.job_requirement_classifier import (
    JOB_REQUIREMENT_CLASSIFICATION_VERSION,
)

from app.ai.job_skill_relationship_verifier import (
    JOB_SKILL_RELATIONSHIP_VERSION,
)

from app.ai.job_experience_education_verifier import (
    JOB_EXPERIENCE_EDUCATION_VERSION,
)

from app.ai.job_qualification_filter import (
    JOB_QUALIFICATION_FILTER_VERSION,
)

from app.ai.job_description_validation import (
    JOB_DESCRIPTION_VALIDATION_VERSION,
)

from app.ai.job_description_pipeline import (
    JOB_DESCRIPTION_PIPELINE_VERSION,
)

from app.services.job_description_preprocessing import (
    JOB_DESCRIPTION_PREPROCESSING_VERSION,
    SourceFormat,
)


JOB_PROFILE_CACHE_VERSION = "1.0"


# ==================================================
# 1. CACHE IDENTITY
# ==================================================


@dataclass(frozen=True)
class JobProfileCacheIdentity:

    source_hash: str

    cache_key: str

    pipeline_versions: dict[str, str]


# ==================================================
# 2. CENTRALIZED PIPELINE VERSION REGISTRY
# ==================================================


def get_job_profile_versions() -> dict[str, str]:

    return {
        "cache": JOB_PROFILE_CACHE_VERSION,

        "schema": JOB_DESCRIPTION_SCHEMA_VERSION,

        "prompt": JOB_DESCRIPTION_PROMPT_VERSION,

        "preprocessing": (
            JOB_DESCRIPTION_PREPROCESSING_VERSION
        ),

        "source_verification": (
            JOB_DESCRIPTION_VERIFICATION_VERSION
        ),

        "requirement_classification": (
            JOB_REQUIREMENT_CLASSIFICATION_VERSION
        ),

        "skill_relationship": (
            JOB_SKILL_RELATIONSHIP_VERSION
        ),

        "experience_education": (
            JOB_EXPERIENCE_EDUCATION_VERSION
        ),

        "qualification_filter": (
            JOB_QUALIFICATION_FILTER_VERSION
        ),

        "validation": (
            JOB_DESCRIPTION_VALIDATION_VERSION
        ),

        "pipeline": (
            JOB_DESCRIPTION_PIPELINE_VERSION
        ),
    }


# ==================================================
# 3. SOURCE HASHING
# ==================================================


def hash_job_description(
    description: str,
) -> str:

    if (
        not isinstance(description, str)
        or not description.strip()
    ):
        raise ValueError(
            "Job description must contain non-empty text."
        )

    return hashlib.sha256(
        description.encode("utf-8")
    ).hexdigest()


# ==================================================
# 4. CANONICAL JSON HASHING
# ==================================================


def hash_cache_payload(payload: dict) -> str:

    serialized = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


# ==================================================
# 5. BUILD COMPLETE CACHE IDENTITY
# ==================================================


def build_job_profile_cache_identity(
    job_id: int,
    description: str,
    config: OllamaConfig,
    source_format: SourceFormat = "text",
) -> JobProfileCacheIdentity:

    if source_format not in {"text", "html"}:
        raise ValueError(
            "Unsupported job description source format."
        )

    source_hash = hash_job_description(
        description
    )

    versions = get_job_profile_versions()

    payload = {
        "job_id": job_id,

        "source_hash": source_hash,

        "source_format": source_format,

        "model_config": asdict(config),

        "pipeline_versions": versions,

        "matching_policy": "disabled",
    }

    cache_key = hash_cache_payload(
        payload
    )

    return JobProfileCacheIdentity(
        source_hash=source_hash,
        cache_key=cache_key,
        pipeline_versions=versions,
    )