from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from sqlalchemy import (
    create_engine,
    event,
)

from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db

from app.models import Company, Job

from app.ai.config import (
    get_job_description_config,
)

from app.ai.ollama_client import (
    OllamaClient,
    OllamaError,
)

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.routers.job_profiles import router

from app.services import job_profile


# ==================================================
# 1. TEST DATA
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
"""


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

        "other_qualifications": [],
    })


# ==================================================
# 2. ISOLATED API AND DATABASE FIXTURE
# ==================================================


@pytest.fixture
def api(tmp_path, monkeypatch):

    database_path = (
        tmp_path / "job_profile_api.db"
    )

    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={
            "check_same_thread": False,
        },
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(
        dbapi_connection,
        connection_record,
    ):

        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)

    TestSession = sessionmaker(
        bind=engine,
        autoflush=False,
    )

    with TestSession() as db:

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

        job_id = job.id

    model = Mock(spec=OllamaClient)

    model.config = get_job_description_config()

    model.chat_structured.return_value = (
        make_profile()
    )

    monkeypatch.setattr(
        job_profile,
        "OllamaClient",
        lambda config=None: model,
    )

    def override_get_db():

        with TestSession() as db:
            yield db

    app = FastAPI()

    app.include_router(
        router,
        prefix="/api/v1/jobs",
    )

    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:

        with TestClient(app) as client:

            yield SimpleNamespace(
                client=client,
                model=model,
                job_id=job_id,
                sessions=TestSession,
                base_url=(
                    f"/api/v1/jobs/{job_id}"
                ),
            )

    finally:

        app.dependency_overrides.clear()
        engine.dispose()


# ==================================================
# 3. SUCCESSFUL ANALYSIS
# ==================================================


def test_analyze_job_creates_verified_profile(api):

    response = api.client.post(
        f"{api.base_url}/analyze"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["job_id"] == api.job_id

    assert data["verification_status"] == "ok"

    assert data["passes_verification_gate"]

    assert not data["eligible_for_matching"]

    assert len(data["cache_key"]) == 64

    assert len(data["source_hash"]) == 64

    assert data["profile"][
        "skill_requirements"
    ][1]["relationship"] == "all_of"

    assert data["verification"][
        "repair_count"
    ] == 1

    assert data["verification"]["issues"] == []

    api.model.chat_structured.assert_called_once()


def test_repeated_analysis_reuses_cache(api):

    first = api.client.post(
        f"{api.base_url}/analyze"
    )

    second = api.client.post(
        f"{api.base_url}/analyze"
    )

    assert first.status_code == 200
    assert second.status_code == 200

    assert first.json() == second.json()

    api.model.chat_structured.assert_called_once()


def test_get_profile_without_additional_inference(api):

    created = api.client.post(
        f"{api.base_url}/analyze"
    )

    saved = api.client.get(
        f"{api.base_url}/profile"
    )

    assert created.status_code == 200
    assert saved.status_code == 200

    assert created.json() == saved.json()

    api.model.chat_structured.assert_called_once()


# ==================================================
# 4. MISSING JOB OR PROFILE
# ==================================================


def test_unanalyzed_job_returns_404(api):

    response = api.client.get(
        f"{api.base_url}/profile"
    )

    assert response.status_code == 404

    assert response.json()["detail"]["code"] == (
        "profile_not_found"
    )

    api.model.chat_structured.assert_not_called()


@pytest.mark.parametrize(
    "method, endpoint",
    [
        ("POST", "analyze"),
        ("GET", "profile"),
    ],
)
def test_missing_job_returns_404(
    api,
    method,
    endpoint,
):

    response = api.client.request(
        method,
        f"/api/v1/jobs/999999/{endpoint}",
    )

    assert response.status_code == 404

    assert response.json()["detail"]["code"] == (
        "job_not_found"
    )

    api.model.chat_structured.assert_not_called()


@pytest.mark.parametrize(
    "method, endpoint",
    [
        ("POST", "analyze"),
        ("GET", "profile"),
    ],
)
def test_missing_description_returns_422(
    api,
    method,
    endpoint,
):

    with api.sessions() as db:

        job = db.get(Job, api.job_id)

        job.description = None

        db.commit()

    response = api.client.request(
        method,
        f"{api.base_url}/{endpoint}",
    )

    assert response.status_code == 422

    assert response.json()["detail"]["code"] == (
        "job_description_required"
    )

    api.model.chat_structured.assert_not_called()


# ==================================================
# 5. FORCE REPROCESSING AND STALE CACHE
# ==================================================


def test_force_reprocessing_calls_model_again(api):

    first = api.client.post(
        f"{api.base_url}/analyze"
    )

    second = api.client.post(
        f"{api.base_url}/analyze",
        params={"force": True},
    )

    assert first.status_code == 200
    assert second.status_code == 200

    assert first.json()["id"] == (
        second.json()["id"]
    )

    assert first.json()["cache_key"] == (
        second.json()["cache_key"]
    )

    assert api.model.chat_structured.call_count == 2


def test_stale_profile_requires_reanalysis(api):

    first = api.client.post(
        f"{api.base_url}/analyze"
    )

    assert first.status_code == 200

    original_key = first.json()["cache_key"]

    with api.sessions() as db:

        job = db.get(Job, api.job_id)

        job.description += (
            "\nExperience with Tableau."
        )

        db.commit()

    stale = api.client.get(
        f"{api.base_url}/profile"
    )

    assert stale.status_code == 409

    assert stale.json()["detail"]["code"] == (
        "stale_profile"
    )

    api.model.chat_structured.assert_called_once()

    refreshed = api.client.post(
        f"{api.base_url}/analyze"
    )

    assert refreshed.status_code == 200

    assert refreshed.json()["cache_key"] != (
        original_key
    )

    assert refreshed.json()[
        "verification_status"
    ] == "review_required"

    assert api.model.chat_structured.call_count == 2


# ==================================================
# 6. REVIEW-REQUIRED PROFILES
# ==================================================


def test_review_required_profile_returns_200(api):

    data = make_profile().model_dump()

    # Deliberately omit a required qualification.

    data["skill_requirements"] = (
        data["skill_requirements"][1:]
    )

    api.model.chat_structured.return_value = (
        JobDescriptionProfile.model_validate(data)
    )

    response = api.client.post(
        f"{api.base_url}/analyze"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["verification_status"] == (
        "review_required"
    )

    assert not result["passes_verification_gate"]

    assert not result["eligible_for_matching"]

    assert result["verification"]["issues"]


# ==================================================
# 7. OLLAMA FAILURE HANDLING
# ==================================================


@pytest.mark.parametrize(
    "error_code, expected_status",
    [
        ("ollama_timeout", 504),
        ("model_not_found", 503),
        ("invalid_structured_output", 502),
        ("incomplete_response", 502),
    ],
)
def test_ollama_errors_are_mapped(
    api,
    error_code,
    expected_status,
):

    api.model.chat_structured.side_effect = (
        OllamaError(
            error_code,
            "Simulated internal AI failure.",
        )
    )

    response = api.client.post(
        f"{api.base_url}/analyze"
    )

    assert response.status_code == expected_status

    assert response.json()["detail"]["code"] == (
        error_code
    )

    # Internal upstream messages are not exposed.

    assert (
        "Simulated internal AI failure"
        not in response.text
    )

    saved = api.client.get(
        f"{api.base_url}/profile"
    )

    assert saved.status_code == 404


# ==================================================
# 8. SOURCE CHANGE DURING ANALYSIS
# ==================================================


def test_source_change_returns_conflict(api):

    def change_source(*args, **kwargs):

        with api.sessions() as db:

            job = db.get(Job, api.job_id)

            job.description += (
                "\nExperience with Tableau."
            )

            db.commit()

        return make_profile()

    api.model.chat_structured.side_effect = (
        change_source
    )

    response = api.client.post(
        f"{api.base_url}/analyze"
    )

    assert response.status_code == 409

    assert response.json()["detail"]["code"] == (
        "source_changed"
    )

    saved = api.client.get(
        f"{api.base_url}/profile"
    )

    assert saved.status_code == 404


# ==================================================
# 9. EMPTY MODEL RESPONSE
# ==================================================


def test_empty_extracted_profile_returns_502(api):

    data = make_profile().model_dump()

    for field, value in data.items():

        data[field] = (
            [] if isinstance(value, list)
            else None
        )

    api.model.chat_structured.return_value = (
        JobDescriptionProfile.model_validate(data)
    )

    response = api.client.post(
        f"{api.base_url}/analyze"
    )

    assert response.status_code == 502

    assert response.json()["detail"]["code"] == (
        "empty_extracted_profile"
    )


# ==================================================
# 10. REQUEST VALIDATION
# ==================================================


def test_invalid_force_parameter_is_rejected(api):

    response = api.client.post(
        f"{api.base_url}/analyze",
        params={"force": "invalid"},
    )

    assert response.status_code == 422

    api.model.chat_structured.assert_not_called()