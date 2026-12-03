import hashlib

from dataclasses import replace

import pytest

from app.ai.config import (
    OllamaConfig,
    get_job_description_config,
)

from app.services import job_profile_cache as cache


# ==================================================
# 1. TEST DATA
# ==================================================


JOB_ID = 1


DESCRIPTION = """
Associate Data Scientist
Example Health Analytics

Required Qualifications:
Python and SQL programming experience.

Preferred Qualifications:
Experience with FastAPI or Flask.
"""


def make_config():

    return OllamaConfig(
        model="gpt-oss:20b",
        num_ctx=32768,
        num_predict=8192,
        read_timeout=300.0,
    )


def build_identity(
    job_id=JOB_ID,
    description=DESCRIPTION,
    config=None,
    source_format="text",
):

    return cache.build_job_profile_cache_identity(
        job_id=job_id,
        description=description,
        config=config or make_config(),
        source_format=source_format,
    )


# ==================================================
# 2. DETERMINISTIC CACHE IDENTITY
# ==================================================


def test_identical_input_produces_identical_identity():

    first = build_identity()
    second = build_identity()

    assert first == second

    assert len(first.source_hash) == 64

    assert len(first.cache_key) == 64

    assert first.source_hash == hashlib.sha256(
        DESCRIPTION.encode("utf-8")
    ).hexdigest()

    assert first.source_hash != first.cache_key

    assert len(first.pipeline_versions) == 11


def test_description_change_invalidates_cache():

    first = build_identity()

    second = build_identity(
        description=(
            DESCRIPTION
            + "\nExperience with Tableau."
        )
    )

    assert first.source_hash != second.source_hash

    assert first.cache_key != second.cache_key


def test_job_identity_changes_cache_key():

    first = build_identity(job_id=1)

    second = build_identity(job_id=2)

    assert first.source_hash == second.source_hash

    assert first.cache_key != second.cache_key


def test_source_format_changes_cache_key():

    first = build_identity(
        source_format="text"
    )

    second = build_identity(
        source_format="html"
    )

    assert first.source_hash == second.source_hash

    assert first.cache_key != second.cache_key


def test_default_job_description_configuration():

    config = get_job_description_config()

    assert config.num_ctx == 32768

    assert config.num_predict == 8192

    assert config.read_timeout == 300.0

    assert config.temperature == 0.0


# ==================================================
# 3. MODEL CONFIGURATION INVALIDATION
# ==================================================


@pytest.mark.parametrize(
    "changes",
    [
        {"model": "qwen3:8b"},
        {"temperature": 0.1},
        {"num_ctx": 65536},
        {"num_predict": 4096},
        {"read_timeout": 180.0},
        {"connect_timeout": 10.0},
    ],
)
def test_model_configuration_invalidates_cache(
    changes,
):

    config = make_config()

    updated_config = replace(
        config,
        **changes,
    )

    first = build_identity(config=config)

    second = build_identity(
        config=updated_config
    )

    assert first.source_hash == second.source_hash

    assert first.cache_key != second.cache_key


# ==================================================
# 4. PIPELINE VERSION INVALIDATION
# ==================================================


@pytest.mark.parametrize(
    "version_constant",
    [
        "JOB_PROFILE_CACHE_VERSION",
        "JOB_DESCRIPTION_SCHEMA_VERSION",
        "JOB_DESCRIPTION_PROMPT_VERSION",
        "JOB_DESCRIPTION_PREPROCESSING_VERSION",
        "JOB_DESCRIPTION_VERIFICATION_VERSION",
        "JOB_REQUIREMENT_CLASSIFICATION_VERSION",
        "JOB_SKILL_RELATIONSHIP_VERSION",
        "JOB_EXPERIENCE_EDUCATION_VERSION",
        "JOB_QUALIFICATION_FILTER_VERSION",
        "JOB_DESCRIPTION_VALIDATION_VERSION",
        "JOB_DESCRIPTION_PIPELINE_VERSION",
    ],
)
def test_pipeline_version_invalidates_cache(
    monkeypatch,
    version_constant,
):

    first = build_identity()

    monkeypatch.setattr(
        cache,
        version_constant,
        "999.0",
    )

    second = build_identity()

    assert first.source_hash == second.source_hash

    assert first.cache_key != second.cache_key

    assert (
        first.pipeline_versions
        != second.pipeline_versions
    )


# ==================================================
# 5. CANONICAL SERIALIZATION
# ==================================================


def test_dictionary_order_does_not_change_hash():

    first = {
        "model": "gpt-oss:20b",
        "temperature": 0.0,
        "versions": {
            "prompt": "1.2",
            "schema": "1.0",
        },
    }

    second = {
        "versions": {
            "schema": "1.0",
            "prompt": "1.2",
        },
        "temperature": 0.0,
        "model": "gpt-oss:20b",
    }

    assert (
        cache.hash_cache_payload(first)
        == cache.hash_cache_payload(second)
    )


# ==================================================
# 6. INVALID INPUT
# ==================================================


@pytest.mark.parametrize(
    "description",
    ["", "   "],
)
def test_empty_description_rejected(
    description,
):

    with pytest.raises(
        ValueError,
        match="non-empty text",
    ):

        build_identity(
            description=description
        )