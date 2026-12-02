import pytest

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import get_db
from app.models import Application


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

def test_complete_application_workflow(client):

    # 1. Capture initial dashboard metrics.
    before = client.get(
        "/api/v1/analytics/overview"
    ).json()

    # 2. Create a company.
    company = client.post(
        "/api/v1/companies/",
        json={
            "name": "Integration Test Company",
            "industry": "Technology",
            "website": "https://example.com"
        }
    )

    assert company.status_code == 201

    company_id = company.json()["id"]

    # 3. Create a job.
    job = client.post(
        "/api/v1/jobs/",
        json={
            "company_id": company_id,
            "title": "Junior Data Analyst",
            "category": "Data Analyst",
            "location": "Minneapolis, MN",
            "work_type": "hybrid",
            "employment_type": "full-time",
            "salary_min": 65000,
            "salary_max": 85000,
            "job_url": "https://example.com/integration-job"
        }
    )

    assert job.status_code == 201

    job_id = job.json()["id"]

    # 4. Record an application.
    application = client.post(
        "/api/v1/applications/",
        json={
            "job_id": job_id,
            "priority": "high",
            "resume_version": "Integration Resume v1",
            "notes": "Applied through career website"
        }
    )

    assert application.status_code == 201

    application_id = application.json()["id"]

    url = f"/api/v1/applications/{application_id}"

    # 5. Progress through the hiring stages.
    for status in (
        "screening",
        "interview",
        "offer",
        "accepted"
    ):

        response = client.patch(
            url,
            json={"status": status}
        )

        assert response.status_code == 200
        assert response.json()["status"] == status

    # 6. Verify complete status history.
    history = client.get(
        f"{url}/events"
    )

    assert history.status_code == 200

    assert [
        event["new_status"]
        for event in history.json()
    ] == [
        "applied",
        "screening",
        "interview",
        "offer",
        "accepted"
    ]

    # 7. Verify updated analytics.
    after = client.get(
        "/api/v1/analytics/overview"
    ).json()

    for field in (
        "total_companies",
        "total_jobs",
        "total_applications",
        "responded_applications",
        "interviewed_applications",
        "offered_applications",
        "closed_applications"
    ):

        assert after[field] == before[field] + 1

    assert (
        after["active_applications"]
        == before["active_applications"]
    )

def test_reminder_analytics_synchronization(
    client, db
):

    application_id = db.scalar(
        select(Application.id)
        .order_by(Application.id)
        .limit(1)
    )

    analytics_url = "/api/v1/analytics/follow-ups"

    params = {
        "as_of": "2026-12-01",
        "timezone_name": "America/Chicago",
        "limit": 100
    }

    before = client.get(
        analytics_url,
        params=params
    ).json()

    # Create a reminder due on the reference date.
    created = client.post(
        "/api/v1/follow-ups/",
        json={
            "application_id": application_id,
            "task": "Prepare for interview",
            "due_at": "2026-12-01T10:00:00-06:00"
        }
    )

    assert created.status_code == 201

    reminder_id = created.json()["id"]

    after = client.get(
        analytics_url,
        params=params
    ).json()

    assert after["pending"] == before["pending"] + 1

    assert (
        after["due_today"]
        == before["due_today"] + 1
    )

    assert any(
        action["id"] == reminder_id
        for action in after["actions"]
    )

    # Complete the reminder.
    completed = client.patch(
        f"/api/v1/follow-ups/{reminder_id}",
        json={"completed": True}
    )

    assert completed.status_code == 200

    final = client.get(
        analytics_url,
        params=params
    ).json()

    assert final["pending"] == before["pending"]

    assert (
        final["completed"]
        == before["completed"] + 1
    )

    assert final["due_today"] == before["due_today"]

    assert not any(
        action["id"] == reminder_id
        for action in final["actions"]
    )

    # Reopen the reminder.
    reopened = client.patch(
        f"/api/v1/follow-ups/{reminder_id}",
        json={"completed": False}
    )

    assert reopened.status_code == 200

    reopened_metrics = client.get(
        analytics_url,
        params=params
    ).json()

    assert (
        reopened_metrics["pending"]
        == before["pending"] + 1
    )

    assert (
        reopened_metrics["completed"]
        == before["completed"]
    )

def test_analytics_cross_endpoint_consistency(client):

    base = "/api/v1/analytics"

    overview = client.get(
        f"{base}/overview"
    ).json()

    pipeline = client.get(
        f"{base}/pipeline"
    ).json()

    conversions = client.get(
        f"{base}/conversions"
    ).json()

    total = overview["total_applications"]

    assert pipeline["total_applications"] == total
    assert conversions["total_applications"] == total

    assert sum(
        stage["count"]
        for stage in pipeline["stages"]
    ) == total

    # Verify grouped analytics totals.
    for endpoint in (
        "categories",
        "companies",
        "resumes"
    ):

        response = client.get(
            f"{base}/{endpoint}"
        )

        assert response.status_code == 200

        data = response.json()

        assert data["total_applications"] == total

        for field in (
            "total_applications",
            "active_applications",
            "responded_applications",
            "interviewed_applications",
            "offered_applications"
        ):

            assert sum(
                group[field]
                for group in data["groups"]
            ) == overview[field]

    # Verify conversion metrics.
    stages = {
        stage["stage"]: stage["count"]
        for stage in conversions["stages"]
    }

    assert stages["applied"] == total

    assert (
        stages["responded"]
        == overview["responded_applications"]
    )

    assert (
        stages["interview"]
        == overview["interviewed_applications"]
    )

    assert (
        stages["offer"]
        == overview["offered_applications"]
    )

def test_frontend_cors_configuration(client):

    for method in ("GET", "POST", "PATCH"):

        response = client.options(
            "/api/v1/applications/1",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": method,
                "Access-Control-Request-Headers": "content-type"
            }
        )

        assert response.status_code == 200

        assert (
            response.headers["access-control-allow-origin"]
            == "http://localhost:5173"
        )

        assert method in response.headers[
            "access-control-allow-methods"
        ]

def test_analytics_api_contract(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    endpoints = (
        "overview",
        "pipeline",
        "conversions",
        "trends",
        "categories",
        "companies",
        "resumes",
        "follow-ups"
    )

    for endpoint in endpoints:

        path = f"/api/v1/analytics/{endpoint}"

        assert path in paths
        assert "get" in paths[path]

        # Analytics endpoints must remain read-only.
        for method in (
            "post",
            "put",
            "patch",
            "delete"
        ):

            assert method not in paths[path]