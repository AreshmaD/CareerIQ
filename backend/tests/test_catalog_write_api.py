import pytest

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import get_db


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


def test_list_companies(client):

    response = client.get("/api/v1/companies/")

    assert response.status_code == 200
    assert len(response.json()) == 20


def test_create_company(client):

    response = client.post(
        "/api/v1/companies/",
        json={
            "name": "Test Analytics Company",
            "industry": "Technology"
        }
    )

    assert response.status_code == 201

    assert (
        response.json()["name"]
        == "Test Analytics Company"
    )

    companies = client.get(
        "/api/v1/companies/"
    ).json()

    assert len(companies) == 21


def test_duplicate_company(client):

    response = client.post(
        "/api/v1/companies/",
        json={
            "name": "careeriq demo company 01"
        }
    )

    assert response.status_code == 409


def test_create_job(client):

    response = client.post(
        "/api/v1/jobs/",
        json={
            "company_id": 1,
            "title": "Junior Data Analyst",
            "category": "Data Analyst",
            "work_type": "hybrid",
            "salary_min": 65000,
            "salary_max": 85000,
            "job_url": "https://example.com/new-job"
        }
    )

    assert response.status_code == 201

    job = response.json()

    assert job["title"] == "Junior Data Analyst"

    saved = client.get(
        f"/api/v1/jobs/{job['id']}"
    )

    assert saved.status_code == 200
    assert saved.json()["id"] == job["id"]


def test_duplicate_job_url(client):

    response = client.post(
        "/api/v1/jobs/",
        json={
            "company_id": 1,
            "title": "Duplicate Job",
            "job_url": "https://example.com/jobs/1"
        }
    )

    assert response.status_code == 409


def test_company_not_found(client):

    response = client.post(
        "/api/v1/jobs/",
        json={
            "company_id": 99999,
            "title": "Junior AI Engineer"
        }
    )

    assert response.status_code == 404


def test_invalid_salary_range(client):

    response = client.post(
        "/api/v1/jobs/",
        json={
            "company_id": 1,
            "title": "Data Analyst",
            "salary_min": 100000,
            "salary_max": 70000
        }
    )

    assert response.status_code == 422


def test_invalid_job_deadline(client):

    response = client.post(
        "/api/v1/jobs/",
        json={
            "company_id": 1,
            "title": "Data Analyst",
            "posted_at": "2026-12-01T00:00:00",
            "deadline": "2026-11-01T00:00:00"
        }
    )

    assert response.status_code == 422