import pytest

from sqlalchemy import (
    create_engine,
    event,
    delete,
    select,
)

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import Base

from app.models import (
    Company,
    Job,
    JobDescriptionProfileRecord,
)


# ==================================================
# 1. ISOLATED TEST DATABASE
# ==================================================


@pytest.fixture
def db():

    engine = create_engine(
        "sqlite:///:memory:"
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(
        dbapi_connection,
        connection_record,
    ):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(
        bind=engine
    )

    try:
        with Session(engine) as session:
            yield session

    finally:
        engine.dispose()


@pytest.fixture
def job_id(db):

    company = Company(
        name="Example Health Analytics",
    )

    db.add(company)
    db.flush()

    job = Job(
        company_id=company.id,
        title="Associate Data Scientist",
        description=(
            "Required Qualifications:\n"
            "Python and SQL."
        ),
        location="Minnesota",
    )

    db.add(job)
    db.commit()

    return job.id


# ==================================================
# 2. PROFILE TEST DATA
# ==================================================


def make_record(job_id, **overrides):

    values = {
        "job_id": job_id,

        "source_hash": "a" * 64,

        "cache_key": "b" * 64,

        "model_name": "gpt-oss:20b",

        "pipeline_versions": {
            "schema": "1.0",
            "prompt": "1.2",
            "pipeline": "1.0",
        },

        "profile_json": {
            "job_title": {
                "value": "Associate Data Scientist",
                "evidence": "Associate Data Scientist",
            },
            "company": None,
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
                    "evidence": ["Python and SQL."],
                }
            ],
            "experience_requirements": [],
            "education_requirements": [],
            "certification_requirements": [],
            "other_qualifications": [],
        },

        "verification_json": {
            "checked_items": 2,
            "retained_items": 2,
            "excluded_items": 0,
            "retention_rate": 1.0,
            "issues": [],
            "repairs": [],
        },

        "verification_status": "ok",
    }

    values.update(overrides)

    return JobDescriptionProfileRecord(
        **values
    )


# ==================================================
# 3. SUCCESSFUL PROFILE STORAGE
# ==================================================


def test_create_job_description_profile(
    db,
    job_id,
):

    record = make_record(job_id)

    db.add(record)
    db.commit()
    db.refresh(record)

    assert record.id is not None

    assert record.job_id == job_id

    assert record.model_name == "gpt-oss:20b"

    assert record.verification_status == "ok"

    assert record.parsed_at is not None

    assert record.passes_verification_gate is False

    assert record.eligible_for_matching is False

    assert record.job.id == job_id


def test_json_fields_are_preserved(
    db,
    job_id,
):

    record = make_record(job_id)

    db.add(record)
    db.commit()

    record_id = record.id

    db.expunge_all()

    saved = db.get(
        JobDescriptionProfileRecord,
        record_id,
    )

    assert saved.profile_json[
        "job_title"
    ]["value"] == "Associate Data Scientist"

    assert saved.profile_json[
        "skill_requirements"
    ][0]["skills"] == ["Python", "SQL"]

    assert saved.pipeline_versions[
        "prompt"
    ] == "1.2"

    assert saved.verification_json[
        "retained_items"
    ] == 2


def test_review_required_profile_can_be_saved(
    db,
    job_id,
):

    record = make_record(
        job_id,
        verification_status="review_required",
        passes_verification_gate=False,
        eligible_for_matching=False,
    )

    db.add(record)
    db.commit()

    assert record.verification_status == (
        "review_required"
    )

    assert record.eligible_for_matching is False


# ==================================================
# 4. RELATIONSHIP CONSTRAINTS
# ==================================================


def test_only_one_profile_per_job(
    db,
    job_id,
):

    first = make_record(job_id)

    db.add(first)
    db.commit()

    second = make_record(
        job_id,
        cache_key="c" * 64,
    )

    db.add(second)

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()

    records = db.scalars(
        select(JobDescriptionProfileRecord)
    ).all()

    assert len(records) == 1


def test_nonexistent_job_is_rejected(db):

    record = make_record(
        job_id=999999,
    )

    db.add(record)

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()


def test_profile_deleted_when_job_deleted(
    db,
    job_id,
):

    record = make_record(job_id)

    db.add(record)
    db.commit()

    record_id = record.id

    # Test the actual database cascade,
    # rather than relying on ORM deletion.

    db.execute(
        delete(Job).where(
            Job.id == job_id
        )
    )

    db.commit()

    remaining = db.scalar(
        select(JobDescriptionProfileRecord)
        .where(
            JobDescriptionProfileRecord.id
            == record_id
        )
    )

    assert remaining is None


# ==================================================
# 5. DATABASE VALIDATION CONSTRAINTS
# ==================================================


@pytest.mark.parametrize(
    "overrides",
    [
        {
            "source_hash": "invalid-hash",
        },
        {
            "cache_key": "invalid-key",
        },
        {
            "verification_status": "unknown",
        },
        {
            "verification_status": "review_required",
            "passes_verification_gate": True,
        },
        {
            "passes_verification_gate": False,
            "eligible_for_matching": True,
        },
        {
            "verification_status": "review_required",
            "passes_verification_gate": True,
            "eligible_for_matching": True,
        },
    ],
)
def test_invalid_profile_constraints(
    db,
    job_id,
    overrides,
):

    record = make_record(
        job_id,
        **overrides,
    )

    db.add(record)

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()