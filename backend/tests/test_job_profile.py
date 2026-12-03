from dataclasses import replace
from unittest.mock import Mock

import pytest

from sqlalchemy import (
    create_engine,
    event,
    select,
    func,
)

from sqlalchemy.orm import Session

from app.database import Base

from app.models import (
    Company,
    Job,
    JobDescriptionProfileRecord,
)

from app.ai.config import OllamaConfig

from app.ai.ollama_client import (
    OllamaClient,
    OllamaError,
)

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.services.job_profile import (
    JobProfileStateError,
    find_saved_job_profile,
    get_current_job_profile,
    analyze_and_save_job_profile,
)


# ==================================================
# 1. TEST SOURCE
# ==================================================


SOURCE = """
Associate Data Scientist
Example Health Analytics

About the Role:
Join our analytics team to develop reliable
machine learning solutions for business decisions.

Required Qualifications:
Python and SQL programming experience.

Preferred Qualifications:
Familiarity with Docker and cloud platforms.

Benefits:
Health insurance and paid time off.
"""


# ==================================================
# 2. TEMPORARY DATABASE
# ==================================================


@pytest.fixture
def db(tmp_path):

    database_path = (
        tmp_path / "job_profiles_test.db"
    )

    engine = create_engine(
        f"sqlite:///{database_path}"
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(
        dbapi_connection,
        connection_record,
    ):

        cursor = dbapi_connection.cursor()

        cursor.execute(
            "PRAGMA foreign_keys=ON"
        )

        cursor.close()

    Base.metadata.create_all(bind=engine)

    try:

        with Session(
            engine,
            autoflush=False,
        ) as session:

            yield session

    finally:

        engine.dispose()


@pytest.fixture
def job_id(db):

    company = Company(
        name="Example Health Analytics"
    )

    db.add(company)

    db.flush()

    job = Job(
        company_id=company.id,
        title="Associate Data Scientist",
        description=SOURCE,
    )

    db.add(job)

    db.commit()

    return job.id


# ==================================================
# 3. MOCK AI RESPONSE
# ==================================================


def make_profile():

    return JobDescriptionProfile.model_validate({
        "job_title": {
            "value": "Associate Data Scientist",
            "evidence": "Associate Data Scientist",
        },

        "company": {
            "value": "Example Health Analytics",
            "evidence": "Example Health Analytics",
        },

        "location": None,

        "employment_type": None,

        "work_arrangement": None,

        "summary": None,

        "responsibilities": [],

        "skill_requirements": [
            {
                "skills": ["Python", "SQL"],
                "relationship": "all_of",
                "level": "required",
                "evidence": [
                    "Python and SQL programming experience."
                ],
            },
            {
                "skills": [
                    "Docker",
                    "cloud platforms",
                ],
                "relationship": "any_of",
                "level": "preferred",
                "evidence": [
                    "Familiarity with Docker and cloud platforms."
                ],
            },
        ],

        "experience_requirements": [],

        "education_requirements": [],

        "certification_requirements": [],

        "other_qualifications": [
            {
                "description": (
                    "Health insurance and paid time off."
                ),
                "level": "preferred",
                "evidence": [
                    "Health insurance and paid time off."
                ],
            }
        ],
    })


def make_client():

    client = Mock(spec=OllamaClient)

    client.config = OllamaConfig(
        model="gpt-oss:20b",
        num_ctx=32768,
        num_predict=8192,
        read_timeout=300.0,
    )

    client.chat_structured.return_value = (
        make_profile()
    )

    return client


def count_profiles(db):

    return db.scalar(
        select(func.count())
        .select_from(
            JobDescriptionProfileRecord
        )
    )


# ==================================================
# 4. PROFILE CREATION AND RETRIEVAL
# ==================================================


def test_first_analysis_creates_profile(
    db,
    job_id,
):

    client = make_client()

    record = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    assert record.id is not None

    assert record.job_id == job_id

    assert record.verification_status == "ok"

    assert record.passes_verification_gate

    assert not record.eligible_for_matching

    assert len(record.source_hash) == 64

    assert len(record.cache_key) == 64

    assert len(record.pipeline_versions) == 11

    assert record.profile_json[
        "skill_requirements"
    ][1]["relationship"] == "all_of"

    assert record.profile_json[
        "other_qualifications"
    ] == []

    assert record.verification_json[
        "repair_count"
    ] == 2

    assert count_profiles(db) == 1

    client.chat_structured.assert_called_once()


def test_find_missing_profile_returns_none(
    db,
    job_id,
):

    assert find_saved_job_profile(
        db,
        job_id,
    ) is None


def test_get_current_profile_without_inference(
    db,
    job_id,
):

    client = make_client()

    created = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    saved = get_current_job_profile(
        db,
        job_id,
        config=client.config,
    )

    assert created.id == saved.id

    assert created.cache_key == saved.cache_key

    client.chat_structured.assert_called_once()


# ==================================================
# 5. CACHE REUSE AND INVALIDATION
# ==================================================


def test_cache_hit_skips_ai_inference(
    db,
    job_id,
):

    client = make_client()

    first = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    original_id = first.id

    original_timestamp = first.parsed_at

    second = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    assert second.id == original_id

    assert second.parsed_at == original_timestamp

    assert count_profiles(db) == 1

    client.chat_structured.assert_called_once()


def test_source_change_invalidates_profile(
    db,
    job_id,
):

    client = make_client()

    first = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    old_key = first.cache_key

    old_source_hash = first.source_hash

    original_id = first.id

    job = db.get(Job, job_id)

    job.description += (
        "\n\nOur company values collaboration."
    )

    db.commit()

    with pytest.raises(
        JobProfileStateError
    ) as error:

        get_current_job_profile(
            db,
            job_id,
            config=client.config,
        )

    assert error.value.code == "stale_profile"

    second = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    assert second.id == original_id

    assert second.cache_key != old_key

    assert second.source_hash != old_source_hash

    assert count_profiles(db) == 1

    assert client.chat_structured.call_count == 2


def test_model_change_invalidates_profile(
    db,
    job_id,
):

    client = make_client()

    first = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    old_key = first.cache_key

    old_hash = first.source_hash

    client.config = replace(
        client.config,
        model="qwen3:8b",
    )

    second = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    assert second.cache_key != old_key

    assert second.source_hash == old_hash

    assert second.model_name == "qwen3:8b"

    assert count_profiles(db) == 1

    assert client.chat_structured.call_count == 2


def test_force_reprocessing(
    db,
    job_id,
):

    client = make_client()

    first = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    original_id = first.id

    original_key = first.cache_key

    second = analyze_and_save_job_profile(
        db,
        job_id,
        force=True,
        client=client,
    )

    assert second.id == original_id

    assert second.cache_key == original_key

    assert count_profiles(db) == 1

    assert client.chat_structured.call_count == 2


# ==================================================
# 6. INVALID SOURCE HANDLING
# ==================================================


def test_job_not_found(db):

    client = make_client()

    with pytest.raises(
        JobProfileStateError
    ) as error:

        analyze_and_save_job_profile(
            db,
            999999,
            client=client,
        )

    assert error.value.code == "job_not_found"

    client.chat_structured.assert_not_called()


def test_missing_job_description(
    db,
    job_id,
):

    client = make_client()

    job = db.get(Job, job_id)

    job.description = None

    db.commit()

    with pytest.raises(
        JobProfileStateError
    ) as error:

        analyze_and_save_job_profile(
            db,
            job_id,
            client=client,
        )

    assert error.value.code == (
        "job_description_required"
    )

    client.chat_structured.assert_not_called()


def test_get_unanalyzed_job_requires_profile(
    db,
    job_id,
):

    with pytest.raises(
        JobProfileStateError
    ) as error:

        get_current_job_profile(
            db,
            job_id,
        )

    assert error.value.code == (
        "profile_not_found"
    )


# ==================================================
# 7. FAILURE AND REVIEW SAFEGUARDS
# ==================================================


def test_failed_reprocessing_preserves_profile(
    db,
    job_id,
):

    client = make_client()

    first = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    original_id = first.id

    original_key = first.cache_key

    original_profile = first.profile_json

    original_timestamp = first.parsed_at

    client.chat_structured.side_effect = (
        OllamaError(
            "ollama_timeout",
            "Simulated inference timeout.",
        )
    )

    with pytest.raises(OllamaError):

        analyze_and_save_job_profile(
            db,
            job_id,
            force=True,
            client=client,
        )

    saved = find_saved_job_profile(
        db,
        job_id,
    )

    assert saved.id == original_id

    assert saved.cache_key == original_key

    assert saved.profile_json == original_profile

    assert saved.parsed_at == original_timestamp

    assert count_profiles(db) == 1


def test_review_required_profile_is_persisted(
    db,
    job_id,
):

    client = make_client()

    data = make_profile().model_dump()

    # Omit a complete required qualification.

    data["skill_requirements"] = (
        data["skill_requirements"][1:]
    )

    client.chat_structured.return_value = (
        JobDescriptionProfile.model_validate(
            data
        )
    )

    record = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    assert record.verification_status == (
        "review_required"
    )

    assert not record.passes_verification_gate

    assert not record.eligible_for_matching

    assert record.verification_json["issues"]

    assert count_profiles(db) == 1


def test_pending_session_changes_are_preserved(
    db,
    job_id,
):

    client = make_client()

    job = db.get(Job, job_id)

    job.title = "Unsaved job title"

    with pytest.raises(
        JobProfileStateError
    ) as error:

        analyze_and_save_job_profile(
            db,
            job_id,
            client=client,
        )

    assert error.value.code == (
        "pending_session_changes"
    )

    assert job.title == "Unsaved job title"

    assert job in db.dirty

    client.chat_structured.assert_not_called()