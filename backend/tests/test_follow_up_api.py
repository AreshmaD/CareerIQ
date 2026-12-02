from datetime import datetime, timedelta, timezone

import pytest

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import get_db


@pytest.fixture
def client(db):

    TestSession = sessionmaker(
        bind=db.get_bind()
    )

    def override_get_db():

        with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    try:

        with TestClient(app) as test_client:
            yield test_client

    finally:

        app.dependency_overrides.pop(
            get_db, None
        )


@pytest.fixture
def reminder_payload():

    due_at = datetime.now(
        timezone.utc
    ) + timedelta(days=7)

    return {
        "application_id": 1,
        "task": "Follow up with recruiter",
        "due_at": due_at.isoformat(),
        "notes": "Test follow-up reminder"
    }


def test_list_follow_ups(client):

    response = client.get(
        "/api/v1/follow-ups/"
    )

    assert response.status_code == 200
    assert len(response.json()) == 15


def test_filter_follow_ups(client):

    pending = client.get(
        "/api/v1/follow-ups/",
        params={"completed": False}
    )

    assert pending.status_code == 200
    assert len(pending.json()) == 13

    assert all(
        not item["completed"]
        for item in pending.json()
    )

    completed = client.get(
        "/api/v1/follow-ups/",
        params={"completed": True}
    )

    assert completed.status_code == 200
    assert len(completed.json()) == 2

    assert all(
        item["completed"]
        for item in completed.json()
    )


def test_filter_by_application(client):

    reminders = client.get(
        "/api/v1/follow-ups/"
    ).json()

    application_id = reminders[0]["application_id"]

    response = client.get(
        "/api/v1/follow-ups/",
        params={"application_id": application_id}
    )

    assert response.status_code == 200
    assert len(response.json()) > 0

    assert all(
        item["application_id"] == application_id
        for item in response.json()
    )


def test_create_follow_up(
    client, reminder_payload
):

    response = client.post(
        "/api/v1/follow-ups/",
        json=reminder_payload
    )

    assert response.status_code == 201

    reminder = response.json()

    assert reminder["completed"] is False
    assert reminder["completed_at"] is None

    assert (
        reminder["application_id"]
        == reminder_payload["application_id"]
    )

    saved = client.get(
        f"/api/v1/follow-ups/{reminder['id']}"
    )

    assert saved.status_code == 200

    assert saved.json()["task"] == (
        reminder_payload["task"]
    )


def test_invalid_application(
    client, reminder_payload
):

    reminder_payload["application_id"] = 99999

    response = client.post(
        "/api/v1/follow-ups/",
        json=reminder_payload
    )

    assert response.status_code == 404


def test_invalid_follow_up_input(
    client, reminder_payload
):

    reminder_payload["task"] = "   "

    response = client.post(
        "/api/v1/follow-ups/",
        json=reminder_payload
    )

    assert response.status_code == 422


def test_complete_and_reopen_follow_up(
    client, reminder_payload
):

    created = client.post(
        "/api/v1/follow-ups/",
        json=reminder_payload
    )

    assert created.status_code == 201

    reminder_id = created.json()["id"]

    url = f"/api/v1/follow-ups/{reminder_id}"

    completed = client.patch(
        url,
        json={"completed": True}
    )

    assert completed.status_code == 200

    assert completed.json()["completed"] is True

    assert (
        completed.json()["completed_at"]
        is not None
    )

    reopened = client.patch(
        url,
        json={"completed": False}
    )

    assert reopened.status_code == 200
    assert reopened.json()["completed"] is False
    assert reopened.json()["completed_at"] is None


def test_repeated_completion(
    client, reminder_payload
):

    created = client.post(
        "/api/v1/follow-ups/",
        json=reminder_payload
    )

    assert created.status_code == 201

    reminder_id = created.json()["id"]

    url = f"/api/v1/follow-ups/{reminder_id}"

    first = client.patch(
        url,
        json={"completed": True}
    )

    second = client.patch(
        url,
        json={"completed": True}
    )

    assert first.status_code == 200
    assert second.status_code == 200

    assert first.json()["completed_at"] is not None

    assert (
        first.json()["completed_at"]
        == second.json()["completed_at"]
    )


def test_edit_follow_up(
    client, reminder_payload
):

    created = client.post(
        "/api/v1/follow-ups/",
        json=reminder_payload
    )

    assert created.status_code == 201

    reminder_id = created.json()["id"]

    new_due_at = datetime.now(
        timezone.utc
    ) + timedelta(days=14)

    response = client.patch(
        f"/api/v1/follow-ups/{reminder_id}",
        json={
            "task": "Prepare for interview",
            "due_at": new_due_at.isoformat(),
            "notes": None
        }
    )

    assert response.status_code == 200

    assert (
        response.json()["task"]
        == "Prepare for interview"
    )

    assert datetime.fromisoformat(
        response.json()["due_at"]
    ) == new_due_at.replace(tzinfo=None)

    assert response.json()["notes"] is None
    assert response.json()["completed"] is False

    # Verify invalid updates are rejected.
    for payload in (
        {},
        {"task": None},
        {"due_at": None},
        {"completed": None}
    ):

        invalid = client.patch(
            f"/api/v1/follow-ups/{reminder_id}",
            json=payload
        )

        assert invalid.status_code == 422


def test_follow_up_not_found(client):

    response = client.get(
        "/api/v1/follow-ups/99999"
    )

    assert response.status_code == 404

    response = client.patch(
        "/api/v1/follow-ups/99999",
        json={"completed": True}
    )

    assert response.status_code == 404