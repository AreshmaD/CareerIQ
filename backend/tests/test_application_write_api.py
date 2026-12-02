from datetime import datetime, timedelta, timezone

import pytest

from fastapi.testclient import TestClient

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import get_db
from app.models import Job, Application

from app.repositories import application_repository


@pytest.fixture
def client(db):

    TestSession = sessionmaker(bind=db.get_bind())

    def override_get_db():

        with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client

    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def available_job_id(db):

    stmt = select(Job.id).where(
        ~Job.application.has()
    ).limit(1)

    return db.scalar(stmt)


def test_create_application(client, available_job_id):

    response = client.post(
        "/api/v1/applications/",
        json={
            "job_id": available_job_id,
            "priority": "high",
            "resume_version": "Resume v1",
            "notes": "Test application"
        }
    )

    assert response.status_code == 201

    application = response.json()

    assert application["status"] == "applied"
    assert application["priority"] == "high"
    assert application["job_id"] == available_job_id


def test_initial_history_event(client, available_job_id):

    response = client.post(
        "/api/v1/applications/",
        json={"job_id": available_job_id}
    )

    assert response.status_code == 201

    application_id = response.json()["id"]

    history = client.get(
        f"/api/v1/applications/{application_id}/events"
    )

    assert history.status_code == 200

    events = history.json()

    assert len(events) == 1
    assert events[0]["old_status"] is None
    assert events[0]["new_status"] == "applied"


def test_duplicate_application(client, db):

    existing = db.scalars(
        select(Application)
    ).first()

    response = client.post(
        "/api/v1/applications/",
        json={"job_id": existing.job_id}
    )

    assert response.status_code == 409


def test_application_job_not_found(client):

    response = client.post(
        "/api/v1/applications/",
        json={"job_id": 99999}
    )

    assert response.status_code == 404


def test_invalid_priority(client, available_job_id):

    response = client.post(
        "/api/v1/applications/",
        json={
            "job_id": available_job_id,
            "priority": "urgent"
        }
    )

    assert response.status_code == 422


def test_future_application_date(
    client, available_job_id
):

    future = datetime.now(
        timezone.utc
    ) + timedelta(days=10)

    response = client.post(
        "/api/v1/applications/",
        json={
            "job_id": available_job_id,
            "applied_at": future.isoformat()
        }
    )

    assert response.status_code == 422


def test_application_transaction_rollback(
    client, db, available_job_id, monkeypatch
):

    def fail_event_creation(*args, **kwargs):
        raise RuntimeError("Simulated event failure")

    monkeypatch.setattr(
        application_repository,
        "create_application_event",
        fail_event_creation
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated event failure"
    ):
        client.post(
            "/api/v1/applications/",
            json={"job_id": available_job_id}
        )

    application = db.scalar(
        select(Application).where(
            Application.job_id == available_job_id
        )
    )

    assert application is None