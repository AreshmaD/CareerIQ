from datetime import timedelta

import pytest

from fastapi.testclient import TestClient

from sqlalchemy import select, delete
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import get_db

from app.models import (
    Company,
    Job,
    Application,
    ApplicationEvent,
    ApplicationStatus,
    FollowUp
)


@pytest.fixture
def client(db):

    TestSession = sessionmaker(
        bind=db.get_bind()
    )

    def override_get_db():

        with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = (
        override_get_db
    )

    try:

        with TestClient(app) as test_client:
            yield test_client

    finally:

        app.dependency_overrides.pop(
            get_db, None
        )


def test_overview_catalog_metrics(client, db):

    response = client.get(
        "/api/v1/analytics/overview"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_companies"] == 20
    assert data["total_jobs"] == 100
    assert data["total_applications"] == 50

    jobs = db.scalars(
        select(Job)
    ).all()

    assert data["active_jobs"] == sum(
        job.is_active for job in jobs
    )

    applications = db.scalars(
        select(Application)
    ).all()

    active_statuses = {
        "applied",
        "screening",
        "assessment",
        "interview",
        "offer"
    }

    expected_active = sum(
        a.status.value in active_statuses
        for a in applications
    )

    assert (
        data["active_applications"]
        == expected_active
    )

    assert (
        data["closed_applications"]
        == 50 - expected_active
    )

    assert data["application_rate"] == 50.0


def test_overview_history_metrics(client, db):

    response = client.get(
        "/api/v1/analytics/overview"
    )

    assert response.status_code == 200

    data = response.json()

    applications = db.scalars(
        select(Application)
    ).all()

    events = db.scalars(
        select(ApplicationEvent)
    ).all()

    applied_dates = {
        a.id: a.applied_at
        for a in applications
    }

    response_statuses = {
        "screening",
        "assessment",
        "interview",
        "offer",
        "accepted",
        "declined",
        "rejected"
    }

    first_responses = {}

    interviewed = set()
    offered = set()

    for event in events:

        application_id = event.application_id

        if (
            event.event_at
            < applied_dates[application_id]
        ):
            continue

        status = event.new_status.value

        if status == "interview":
            interviewed.add(application_id)

        if status in {
            "offer", "accepted", "declined"
        }:
            offered.add(application_id)

        if status in response_statuses:

            existing = first_responses.get(
                application_id
            )

            if (
                existing is None
                or event.event_at < existing
            ):

                first_responses[application_id] = (
                    event.event_at
                )

    assert data["responded_applications"] == len(
        first_responses
    )

    assert data["interviewed_applications"] == len(
        interviewed
    )

    assert data["offered_applications"] == len(
        offered
    )

    total = len(applications)

    assert data["response_rate"] == round(
        len(first_responses) / total * 100, 2
    )

    assert data["interview_rate"] == round(
        len(interviewed) / total * 100, 2
    )

    assert data["offer_rate"] == round(
        len(offered) / total * 100, 2
    )

    response_days = [
        (
            response_at - applied_dates[app_id]
        ).total_seconds() / 86400
        for app_id, response_at
        in first_responses.items()
    ]

    if response_days:

        expected_average = (
            sum(response_days) / len(response_days)
        )

        assert data["average_response_days"] == (
            pytest.approx(
                expected_average,
                abs=0.01
            )
        )

    else:

        assert data["average_response_days"] is None

def test_repeated_interviews_are_counted_once(
    client, db
):

    application = db.scalars(
        select(Application)
    ).first()

    application_id = application.id
    applied_at = application.applied_at

    # Keep one application in the isolated test DB.
    db.execute(delete(FollowUp))
    db.execute(delete(ApplicationEvent))

    db.execute(
        delete(Application).where(
            Application.id != application_id
        )
    )

    S = ApplicationStatus

    application.status = S.REJECTED

    history = [
        (None, S.APPLIED, 0),
        (S.APPLIED, S.SCREENING, 2),
        (S.SCREENING, S.INTERVIEW, 4),
        (S.INTERVIEW, S.ASSESSMENT, 5),
        (S.ASSESSMENT, S.INTERVIEW, 7),
        (S.INTERVIEW, S.REJECTED, 10)
    ]

    for old_status, new_status, days in history:

        db.add(
            ApplicationEvent(
                application_id=application_id,
                old_status=old_status,
                new_status=new_status,
                event_at=(
                    applied_at + timedelta(days=days)
                ),
                source="manual"
            )
        )

    db.commit()

    response = client.get(
        "/api/v1/analytics/overview"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_applications"] == 1
    assert data["active_applications"] == 0
    assert data["closed_applications"] == 1

    assert data["interviewed_applications"] == 1
    assert data["responded_applications"] == 1
    assert data["offered_applications"] == 0

    assert data["interview_rate"] == 100.0
    assert data["offer_rate"] == 0.0
    assert data["average_response_days"] == 2.0


def test_overview_without_applications(client, db):

    db.execute(delete(FollowUp))
    db.execute(delete(ApplicationEvent))
    db.execute(delete(Application))

    db.commit()

    response = client.get(
        "/api/v1/analytics/overview"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_jobs"] == 100
    assert data["total_applications"] == 0

    assert data["active_applications"] == 0
    assert data["closed_applications"] == 0

    assert data["application_rate"] == 0.0
    assert data["response_rate"] == 0.0
    assert data["interview_rate"] == 0.0
    assert data["offer_rate"] == 0.0

    assert data["average_response_days"] is None


def test_overview_empty_database(client, db):

    # Delete child records before parent records.
    db.execute(delete(FollowUp))
    db.execute(delete(ApplicationEvent))
    db.execute(delete(Application))
    db.execute(delete(Job))
    db.execute(delete(Company))

    db.commit()

    response = client.get(
        "/api/v1/analytics/overview"
    )

    assert response.status_code == 200

    data = response.json()

    for key, value in data.items():

        if key == "average_response_days":

            assert value is None

        else:

            assert value == 0