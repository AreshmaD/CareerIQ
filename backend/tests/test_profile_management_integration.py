import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.database import get_db

from app.models import (
    Base,
    Company,
    Job,
    ResumeDocument,
)

from app.routers.profiles import router

from app.ai import job_description_pipeline

from app.services.job_profile import (
    analyze_and_save_job_profile,
)

from evaluations.job_description_fault_injection import (
    make_source,
    make_profile,
    skill,
)


BASE_URL = "/api/v1/profiles"


@pytest.fixture
def environment(tmp_path):

    engine = create_engine(
        f"sqlite:///{tmp_path / 'integration.db'}",
        connect_args={
            "check_same_thread": False,
        },
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)

    with Session(engine) as db:

        company = Company(
            name="Integration Test Company",
        )

        db.add(company)
        db.flush()

        job = Job(
            company_id=company.id,
            title="Software Engineer",
            category="Technology",
            description=make_source(
                "Experience with Python."
            ),
        )

        db.add(job)

        resumes = []

        for number in (1, 2):

            resume = ResumeDocument(
                original_filename=f"resume_{number}.pdf",
                storage_key=f"resume_{number}.pdf",
                extension=".pdf",
                content_type="application/pdf",
                size_bytes=100,
                sha256=str(number) * 64,
            )

            db.add(resume)
            resumes.append(resume)

        db.flush()

        job_id = job.id

        resume_ids = [
            resume.id for resume in resumes
        ]

        db.commit()

    app = FastAPI()

    app.include_router(
        router,
        prefix="/api/v1",
    )

    def override_get_db():

        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:

        with TestClient(app) as client:

            yield {
                "client": client,
                "engine": engine,
                "job_id": job_id,
                "resume_ids": resume_ids,
            }

    finally:

        engine.dispose()


# ==================================================
# 1. ACTIVE RESUME LIFECYCLE
# ==================================================


def test_active_resume_lifecycle(environment):

    client = environment["client"]

    first_id, second_id = environment["resume_ids"]

    url = f"{BASE_URL}/active-resume"

    # No initial selection.

    response = client.get(url)

    assert response.status_code == 200

    assert response.json() == {
        "resume_id": None,
    }

    # Select the first resume.

    response = client.put(
        url,
        json={"resume_id": first_id},
    )

    assert response.status_code == 200

    assert client.get(url).json() == {
        "resume_id": first_id,
    }

    # Switch to the second resume.

    response = client.put(
        url,
        json={"resume_id": second_id},
    )

    assert response.status_code == 200

    assert client.get(url).json() == {
        "resume_id": second_id,
    }

    # Invalid selection must preserve the current one.

    response = client.put(
        url,
        json={"resume_id": 999999},
    )

    assert response.status_code == 404

    assert client.get(url).json() == {
        "resume_id": second_id,
    }

    # Clear the selection.

    response = client.delete(url)

    assert response.status_code == 200

    assert client.get(url).json() == {
        "resume_id": None,
    }

    # Verify that both original resumes still exist.

    with Session(environment["engine"]) as db:

        assert db.get(
            ResumeDocument,
            first_id,
        ) is not None

        assert db.get(
            ResumeDocument,
            second_id,
        ) is not None


# ==================================================
# 2. MATCHING READINESS AND PROFILE FRESHNESS
# ==================================================


def test_matching_readiness_lifecycle(
    environment,
    monkeypatch,
):

    client = environment["client"]

    engine = environment["engine"]

    job_id = environment["job_id"]

    resume_id = environment["resume_ids"][0]

    url = (
        f"{BASE_URL}/jobs/"
        f"{job_id}/matching-readiness"
    )

    # Initially, neither profile is prepared.

    response = client.get(url)

    assert response.status_code == 200

    body = response.json()

    assert not body["profiles_ready"]

    assert "no_active_resume" in body["blockers"]

    assert "job_missing" in body["blockers"]

    assert not body["automatic_matching_allowed"]

    # Select an unprocessed resume.

    response = client.put(
        f"{BASE_URL}/active-resume",
        json={"resume_id": resume_id},
    )

    assert response.status_code == 200

    body = client.get(url).json()

    assert body["active_resume_id"] == resume_id

    assert "resume_missing" in body["blockers"]

    # Simulate a valid LLM extraction.
    # Everything after extraction remains real.

    raw_profile = make_profile(
        skills=[
            skill(
                ["Python"],
                "Experience with Python.",
            )
        ],
    )

    monkeypatch.setattr(
        job_description_pipeline,
        "parse_prepared_job_description",
        lambda *args, **kwargs: raw_profile,
    )

    # Execute the real job analysis and persistence.

    with Session(engine) as db:

        analyze_and_save_job_profile(
            db,
            job_id,
        )

    response = client.get(url)

    assert response.status_code == 200

    body = response.json()

    assert (
        body["job_readiness"]["status"]
        == "verified"
    )

    assert body["blockers"] == [
        "resume_missing",
    ]

    assert not body["profiles_ready"]

    assert not body["automatic_matching_allowed"]

    # Change the original job description.

    with Session(engine) as db:

        job = db.get(Job, job_id)

        job.description += (
            "\nExperience with SQL is required."
        )

        db.commit()

    # The old profile must no longer be current.

    response = client.get(url)

    assert response.status_code == 200

    body = response.json()

    assert (
        body["job_readiness"]["status"]
        == "stale"
    )

    assert "job_stale" in body["blockers"]

    assert "resume_missing" in body["blockers"]

    assert not body["profiles_ready"]

    assert not body["automatic_matching_allowed"]