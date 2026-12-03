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

# ==================================================
# 8. CONCURRENCY AND SINGLE-FLIGHT TESTS
# ==================================================


@pytest.mark.parametrize(
    "force_second, expected_calls",
    [
        (False, 1),
        (True, 2),
    ],
)
def test_concurrent_analysis_requests(
    db,
    job_id,
    force_second,
    expected_calls,
):

    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    engine = db.get_bind()

    db.rollback()

    first_client = make_client()
    second_client = make_client()

    inference_started = Event()
    release_inference = Event()
    second_started = Event()

    def slow_inference(*args, **kwargs):

        inference_started.set()

        if not release_inference.wait(timeout=5):
            raise RuntimeError(
                "Test inference was not released."
            )

        return make_profile()

    first_client.chat_structured.side_effect = (
        slow_inference
    )

    def worker(client, force=False, started=None):

        with Session(
            engine,
            autoflush=False,
        ) as session:

            if started is not None:
                started.set()

            record = analyze_and_save_job_profile(
                session,
                job_id,
                force=force,
                client=client,
            )

            return {
                "id": record.id,
                "cache_key": record.cache_key,
                "parsed_at": record.parsed_at,
            }

    with ThreadPoolExecutor(
        max_workers=2
    ) as executor:

        first_future = executor.submit(
            worker,
            first_client,
        )

        try:

            assert inference_started.wait(
                timeout=5
            )

            second_future = executor.submit(
                worker,
                second_client,
                force_second,
                second_started,
            )

            assert second_started.wait(
                timeout=5
            )

            # The first request still holds the lock.

            assert not second_future.done()

        finally:

            release_inference.set()

        first = first_future.result(timeout=10)

        second = second_future.result(timeout=10)

    assert first["id"] == second["id"]

    assert (
        first["cache_key"]
        == second["cache_key"]
    )

    if not force_second:

        assert (
            first["parsed_at"]
            == second["parsed_at"]
        )

    total_calls = (
        first_client.chat_structured.call_count
        + second_client.chat_structured.call_count
    )

    assert total_calls == expected_calls

    assert count_profiles(db) == 1


def test_different_jobs_have_independent_locks(db):

    from concurrent.futures import ThreadPoolExecutor

    from app.services.job_profile_locks import (
        job_profile_lock,
    )

    engine = db.get_bind()

    def acquire_different_job():

        with job_profile_lock(engine, 2):

            return True

    with ThreadPoolExecutor(
        max_workers=1
    ) as executor:

        with job_profile_lock(engine, 1):

            future = executor.submit(
                acquire_different_job
            )

            assert future.result(timeout=5) is True


# ==================================================
# 9. SOURCE CHANGES DURING INFERENCE
# ==================================================


def test_source_change_during_inference(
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
    original_hash = first.source_hash

    engine = db.get_bind()

    def change_source_during_inference(
        *args,
        **kwargs,
    ):

        with Session(engine) as other_db:

            job = other_db.get(Job, job_id)

            job.description += (
                "\nNew qualification: Tableau."
            )

            other_db.commit()

        return make_profile()

    client.chat_structured.side_effect = (
        change_source_during_inference
    )

    with pytest.raises(
        JobProfileStateError
    ) as error:

        analyze_and_save_job_profile(
            db,
            job_id,
            force=True,
            client=client,
        )

    assert error.value.code == "source_changed"

    saved = find_saved_job_profile(
        db,
        job_id,
    )

    assert saved.id == original_id

    assert saved.cache_key == original_key

    assert saved.source_hash == original_hash

    assert count_profiles(db) == 1

    # The previous profile still exists,
    # but it must no longer be served as current.

    with pytest.raises(
        JobProfileStateError
    ) as stale_error:

        get_current_job_profile(
            db,
            job_id,
            config=client.config,
        )

    assert stale_error.value.code == "stale_profile"


def test_job_deleted_during_inference(
    db,
    job_id,
):

    client = make_client()

    analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    engine = db.get_bind()

    def delete_job_during_inference(
        *args,
        **kwargs,
    ):

        with Session(engine) as other_db:

            job = other_db.get(Job, job_id)

            other_db.delete(job)

            other_db.commit()

        return make_profile()

    client.chat_structured.side_effect = (
        delete_job_during_inference
    )

    with pytest.raises(
        JobProfileStateError
    ) as error:

        analyze_and_save_job_profile(
            db,
            job_id,
            force=True,
            client=client,
        )

    assert error.value.code == "source_changed"

    assert db.get(Job, job_id) is None

    assert count_profiles(db) == 0


# ==================================================
# 10. DATABASE WRITE FAILURE AND RECOVERY
# ==================================================


def test_failed_database_write_preserves_profile(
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

    def fail_profile_write(
        session,
        flush_context,
        instances,
    ):

        records = [
            *session.new,
            *session.dirty,
        ]

        if any(
            isinstance(
                record,
                JobDescriptionProfileRecord,
            )
            for record in records
        ):

            raise RuntimeError(
                "Simulated database write failure."
            )

    event.listen(
        db,
        "before_flush",
        fail_profile_write,
    )

    try:

        with pytest.raises(
            RuntimeError,
            match="Simulated database write failure",
        ):

            analyze_and_save_job_profile(
                db,
                job_id,
                force=True,
                client=client,
            )

    finally:

        event.remove(
            db,
            "before_flush",
            fail_profile_write,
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

    # Verify that the lock and database session
    # remain usable after the exception.

    recovered = analyze_and_save_job_profile(
        db,
        job_id,
        force=True,
        client=client,
    )

    assert recovered.id == original_id

    assert recovered.verification_status == "ok"

    assert count_profiles(db) == 1

    assert client.chat_structured.call_count == 3

# ==================================================
# 11. DATABASE REOPENING AND CACHE PERSISTENCE
# ==================================================


def test_profile_survives_database_reopening(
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
    original_timestamp = first.parsed_at
    original_profile = first.profile_json

    database_url = db.get_bind().url

    db.rollback()

    # Create a completely new SQLAlchemy engine
    # connected to the same SQLite database.

    reopened_engine = create_engine(database_url)

    try:

        with Session(reopened_engine) as reopened_db:

            new_client = make_client()

            saved = analyze_and_save_job_profile(
                reopened_db,
                job_id,
                client=new_client,
            )

            assert saved.id == original_id

            assert saved.cache_key == original_key

            assert saved.parsed_at == original_timestamp

            assert saved.profile_json == original_profile

            assert saved.verification_status == "ok"

            assert not saved.eligible_for_matching

            new_client.chat_structured.assert_not_called()

    finally:

        reopened_engine.dispose()


# ==================================================
# 12. PIPELINE VERSION INVALIDATION
# ==================================================


def test_pipeline_version_change_reprocesses_profile(
    db,
    job_id,
    monkeypatch,
):

    from app.services import job_profile_cache

    client = make_client()

    first = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    original_id = first.id
    original_key = first.cache_key
    original_hash = first.source_hash

    monkeypatch.setattr(
        job_profile_cache,
        "JOB_DESCRIPTION_VALIDATION_VERSION",
        "999.0",
    )

    with pytest.raises(JobProfileStateError) as error:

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

    assert second.cache_key != original_key

    assert second.source_hash == original_hash

    assert second.pipeline_versions[
        "validation"
    ] == "999.0"

    assert client.chat_structured.call_count == 2

    assert count_profiles(db) == 1


# ==================================================
# 13. UNRELATED JOB METADATA CHANGES
# ==================================================


def test_unrelated_metadata_does_not_invalidate_cache(
    db,
    job_id,
):

    client = make_client()

    first = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    original_key = first.cache_key
    original_timestamp = first.parsed_at

    job = db.get(Job, job_id)

    job.category = "Data Science"

    job.is_active = False

    db.commit()

    second = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    assert second.cache_key == original_key

    assert second.parsed_at == original_timestamp

    assert count_profiles(db) == 1

    client.chat_structured.assert_called_once()


# ==================================================
# 14. INDEPENDENT JOB PROFILES
# ==================================================


def test_different_jobs_have_independent_profiles(
    db,
    job_id,
):

    client = make_client()

    first_job = db.get(Job, job_id)

    second_job = Job(
        company_id=first_job.company_id,
        title=first_job.title,
        description=first_job.description,
    )

    db.add(second_job)
    db.commit()

    second_job_id = second_job.id

    first = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    second = analyze_and_save_job_profile(
        db,
        second_job_id,
        client=client,
    )

    assert first.id != second.id

    assert first.job_id != second.job_id

    # Identical descriptions have identical source hashes.

    assert first.source_hash == second.source_hash

    # Different jobs have independent cache identities.

    assert first.cache_key != second.cache_key

    assert count_profiles(db) == 2

    assert client.chat_structured.call_count == 2


# ==================================================
# 15. FAILED REFRESH OF STALE PROFILE
# ==================================================


def test_failed_stale_profile_refresh_preserves_record(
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

    job = db.get(Job, job_id)

    job.description += (
        "\nExperience with Tableau."
    )

    db.commit()

    client.chat_structured.side_effect = OllamaError(
        "ollama_timeout",
        "Simulated refresh failure.",
    )

    with pytest.raises(OllamaError):

        analyze_and_save_job_profile(
            db,
            job_id,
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

    # Preserve the previous profile, but never
    # return outdated information as current.

    with pytest.raises(JobProfileStateError) as error:

        get_current_job_profile(
            db,
            job_id,
            config=client.config,
        )

    assert error.value.code == "stale_profile"


# ==================================================
# 16. REVIEW-REQUIRED CACHE SAFETY
# ==================================================


def test_review_required_profile_can_be_reused(
    db,
    job_id,
):

    client = make_client()

    data = make_profile().model_dump()

    # Deliberately omit a required qualification.

    data["skill_requirements"] = (
        data["skill_requirements"][1:]
    )

    client.chat_structured.return_value = (
        JobDescriptionProfile.model_validate(data)
    )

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

    assert second.verification_status == (
        "review_required"
    )

    assert not second.passes_verification_gate

    assert not second.eligible_for_matching

    assert second.verification_json["issues"]

    assert count_profiles(db) == 1

    client.chat_structured.assert_called_once()


# ==================================================
# 17. STRUCTURED PROFILE ROUND TRIP
# ==================================================


def test_saved_profile_matches_pydantic_schema(
    db,
    job_id,
):

    client = make_client()

    record = analyze_and_save_job_profile(
        db,
        job_id,
        client=client,
    )

    record_id = record.id

    db.expunge_all()

    saved = db.get(
        JobDescriptionProfileRecord,
        record_id,
    )

    reconstructed = (
        JobDescriptionProfile.model_validate(
            saved.profile_json
        )
    )

    assert reconstructed.job_title.value == (
        "Associate Data Scientist"
    )

    assert len(reconstructed.skill_requirements) == 2

    assert reconstructed.skill_requirements[
        1
    ].relationship == "all_of"

    assert reconstructed.other_qualifications == []

    assert reconstructed.model_dump(
        mode="json"
    ) == saved.profile_json

    assert saved.verification_json[
        "status"
    ] == saved.verification_status

    assert saved.verification_json[
        "passes_verification_gate"
    ] == saved.passes_verification_gate

    assert saved.verification_json[
        "eligible_for_matching"
    ] == saved.eligible_for_matching