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


def test_health_check(client):

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_list_jobs(client):

    response = client.get("/api/v1/jobs/")

    assert response.status_code == 200
    assert len(response.json()) == 100


def test_filter_jobs_by_category(client):

    response = client.get(
        "/api/v1/jobs/",
        params={"category": "Data Analyst"}
    )

    assert response.status_code == 200

    jobs = response.json()

    assert len(jobs) == 30

    for job in jobs:
        assert job["category"] == "Data Analyst"


def test_job_pagination(client):

    response = client.get(
        "/api/v1/jobs/",
        params={"limit": 5}
    )

    assert response.status_code == 200
    assert len(response.json()) == 5


def test_job_not_found(client):

    response = client.get(
        "/api/v1/jobs/99999"
    )

    assert response.status_code == 404