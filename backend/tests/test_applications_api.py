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
        app.dependency_overrides.pop(get_db, None)


def test_list_applications(client):

    response = client.get(
        "/api/v1/applications/"
    )

    assert response.status_code == 200
    assert len(response.json()) == 50


def test_filter_applications_by_status(client):

    response = client.get(
        "/api/v1/applications/",
        params={"status": "interview"}
    )

    assert response.status_code == 200

    applications = response.json()

    assert len(applications) == 10

    for application in applications:
        assert application["status"] == "interview"


def test_filter_applications_by_priority(client):

    response = client.get(
        "/api/v1/applications/",
        params={"priority": "high"}
    )

    assert response.status_code == 200

    applications = response.json()

    assert len(applications) > 0

    for application in applications:
        assert application["priority"] == "high"


def test_get_application_details(client):

    response = client.get(
        "/api/v1/applications/1"
    )

    assert response.status_code == 200

    application = response.json()

    assert application["id"] == 1
    assert "job" in application
    assert "company" in application["job"]


def test_application_history(client):

    application = client.get(
        "/api/v1/applications/1"
    ).json()

    response = client.get(
        "/api/v1/applications/1/events"
    )

    assert response.status_code == 200

    events = response.json()

    assert len(events) >= 1
    assert events[0]["old_status"] is None
    assert events[0]["new_status"] == "applied"

    assert (
        events[-1]["new_status"]
        == application["status"]
    )

    for previous, current in zip(
        events, events[1:]
    ):

        assert (
            current["old_status"]
            == previous["new_status"]
        )


def test_application_not_found(client):

    response = client.get(
        "/api/v1/applications/99999"
    )

    assert response.status_code == 404

    history_response = client.get(
        "/api/v1/applications/99999/events"
    )

    assert history_response.status_code == 404