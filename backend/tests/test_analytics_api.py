from datetime import timedelta, date, datetime, timedelta
import pytest

from fastapi.testclient import TestClient

from sqlalchemy import select, delete, update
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

from app.services.analytics_service import (
    get_local_day_boundaries
)

from zoneinfo import ZoneInfo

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

def test_pipeline_distribution(client, db):

    response = client.get(
        "/api/v1/analytics/pipeline"
    )

    assert response.status_code == 200

    data = response.json()

    applications = db.scalars(
        select(Application)
    ).all()

    assert data["total_applications"] == len(
        applications
    )

    stages = data["stages"]

    assert len(stages) == len(ApplicationStatus)

    assert {
        stage["status"] for stage in stages
    } == {
        status.value for status in ApplicationStatus
    }

    for stage in stages:

        expected_count = sum(
            a.status.value == stage["status"]
            for a in applications
        )

        assert stage["count"] == expected_count

        assert stage["percentage"] == round(
            expected_count / len(applications) * 100,
            2
        )

    assert sum(
        stage["count"] for stage in stages
    ) == len(applications)


def test_conversion_metrics(client, db):

    response = client.get(
        "/api/v1/analytics/conversions"
    )

    assert response.status_code == 200

    data = response.json()

    overview = client.get(
        "/api/v1/analytics/overview"
    ).json()

    stages = {
        stage["stage"]: stage
        for stage in data["stages"]
    }

    assert (
        data["total_applications"]
        == overview["total_applications"]
    )

    assert stages["applied"]["count"] == 50

    assert (
        stages["responded"]["count"]
        == overview["responded_applications"]
    )

    assert (
        stages["interview"]["count"]
        == overview["interviewed_applications"]
    )

    assert (
        stages["offer"]["count"]
        == overview["offered_applications"]
    )

    accepted_ids = set(
        db.scalars(
            select(ApplicationEvent.application_id)
            .join(
                Application,
                Application.id
                == ApplicationEvent.application_id
            )
            .where(
                ApplicationEvent.new_status
                == ApplicationStatus.ACCEPTED,
                ApplicationEvent.event_at
                >= Application.applied_at
            )
        ).all()
    )

    assert stages["accepted"]["count"] == len(
        accepted_ids
    )

    for stage in stages.values():

        assert stage["conversion_rate"] == round(
            stage["count"]
            / data["total_applications"] * 100,
            2
        )


def test_conversion_skipped_interview(client, db):

    application = db.scalars(
        select(Application)
    ).first()

    application_id = application.id
    applied_at = application.applied_at

    db.execute(delete(FollowUp))
    db.execute(delete(ApplicationEvent))

    db.execute(
        delete(Application).where(
            Application.id != application_id
        )
    )

    S = ApplicationStatus

    application.status = S.ACCEPTED

    history = [
        (None, S.APPLIED, 0),
        (S.APPLIED, S.OFFER, 2),
        (S.OFFER, S.ACCEPTED, 3)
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
        "/api/v1/analytics/conversions"
    )

    assert response.status_code == 200

    stages = {
        stage["stage"]: stage
        for stage in response.json()["stages"]
    }

    assert stages["applied"]["count"] == 1
    assert stages["responded"]["count"] == 1
    assert stages["interview"]["count"] == 0
    assert stages["offer"]["count"] == 1
    assert stages["accepted"]["count"] == 1

    assert stages["interview"]["conversion_rate"] == 0.0
    assert stages["accepted"]["conversion_rate"] == 100.0


def test_empty_pipeline_and_conversions(client, db):

    db.execute(delete(FollowUp))
    db.execute(delete(ApplicationEvent))
    db.execute(delete(Application))

    db.commit()

    pipeline = client.get(
        "/api/v1/analytics/pipeline"
    )

    conversions = client.get(
        "/api/v1/analytics/conversions"
    )

    assert pipeline.status_code == 200
    assert conversions.status_code == 200

    pipeline_data = pipeline.json()
    conversion_data = conversions.json()

    assert pipeline_data["total_applications"] == 0
    assert conversion_data["total_applications"] == 0

    assert len(
        pipeline_data["stages"]
    ) == len(ApplicationStatus)

    assert len(conversion_data["stages"]) == 5

    for stage in pipeline_data["stages"]:

        assert stage["count"] == 0
        assert stage["percentage"] == 0.0

    for stage in conversion_data["stages"]:

        assert stage["count"] == 0
        assert stage["conversion_rate"] == 0.0


def test_conversions_without_history(client, db):

    db.execute(delete(ApplicationEvent))

    db.commit()

    response = client.get(
        "/api/v1/analytics/conversions"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_applications"] == 50

    stages = {
        stage["stage"]: stage
        for stage in data["stages"]
    }

    assert stages["applied"]["count"] == 50

    for stage in (
        "responded",
        "interview",
        "offer",
        "accepted"
    ):

        assert stages[stage]["count"] == 0
        assert stages[stage]["conversion_rate"] == 0.0

def test_weekly_trends(client, db):

    reference_date = date(2026, 12, 1)

    response = client.get(
        "/api/v1/analytics/trends",
        params={
            "interval": "weekly",
            "periods": 12,
            "as_of": reference_date.isoformat()
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["interval"] == "weekly"
    assert data["periods"] == 12
    assert len(data["points"]) == 12

    applications = db.scalars(
        select(Application)
    ).all()

    for point in data["points"]:

        start = date.fromisoformat(
            point["start_date"]
        )

        end = date.fromisoformat(
            point["end_date"]
        )

        assert start.weekday() == 0

        expected = sum(
            start <= a.applied_at.date() <= end
            for a in applications
        )

        assert point["applications"] == expected

    expected_total = sum(
        point["applications"]
        for point in data["points"]
    )

    assert (
        data["total_applications"]
        == expected_total
    )

    assert data["average_applications"] == round(
        expected_total / 12, 2
    )

    assert (
        data["points"][-1]["end_date"]
        == "2026-12-01"
    )


def test_weekly_date_boundaries(client, db):

    # Move existing records outside the test window.
    db.execute(
        update(Application).values(
            applied_at=datetime(2025, 1, 1)
        )
    )

    application_ids = db.scalars(
        select(Application.id)
        .order_by(Application.id)
        .limit(6)
    ).all()

    dates = [
        datetime(2026, 11, 22, 23, 59),
        datetime(2026, 11, 23, 0, 0),
        datetime(2026, 11, 29, 23, 59),
        datetime(2026, 11, 30, 0, 0),
        datetime(2026, 12, 1, 23, 59),
        datetime(2026, 12, 2, 0, 0)
    ]

    for application_id, applied_at in zip(
        application_ids, dates
    ):

        db.execute(
            update(Application)
            .where(
                Application.id == application_id
            )
            .values(applied_at=applied_at)
        )

    db.commit()

    response = client.get(
        "/api/v1/analytics/trends",
        params={
            "interval": "weekly",
            "periods": 2,
            "as_of": "2026-12-01"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert [
        point["applications"]
        for point in data["points"]
    ] == [2, 2]

    assert data["total_applications"] == 4


def test_monthly_trends(client, db):

    db.execute(
        update(Application).values(
            applied_at=datetime(2025, 1, 1)
        )
    )

    application_ids = db.scalars(
        select(Application.id)
        .order_by(Application.id)
        .limit(3)
    ).all()

    dates = [
        datetime(2025, 12, 31),
        datetime(2026, 2, 1),
        datetime(2026, 2, 2)
    ]

    for application_id, applied_at in zip(
        application_ids, dates
    ):

        db.execute(
            update(Application)
            .where(
                Application.id == application_id
            )
            .values(applied_at=applied_at)
        )

    db.commit()

    response = client.get(
        "/api/v1/analytics/trends",
        params={
            "interval": "monthly",
            "periods": 3,
            "as_of": "2026-02-01"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert [
        point["start_date"]
        for point in data["points"]
    ] == [
        "2025-12-01",
        "2026-01-01",
        "2026-02-01"
    ]

    assert [
        point["applications"]
        for point in data["points"]
    ] == [1, 0, 1]

    assert data["total_applications"] == 2

    assert data["average_applications"] == 0.67

    assert data["peak_period"] == "2025-12-01"


def test_empty_application_trends(client, db):

    db.execute(delete(FollowUp))
    db.execute(delete(ApplicationEvent))
    db.execute(delete(Application))

    db.commit()

    response = client.get(
        "/api/v1/analytics/trends",
        params={
            "interval": "weekly",
            "periods": 4,
            "as_of": "2026-12-01"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_applications"] == 0
    assert data["average_applications"] == 0.0
    assert data["peak_period"] is None

    assert len(data["points"]) == 4

    assert all(
        point["applications"] == 0
        for point in data["points"]
    )


def test_invalid_trend_parameters(client):

    invalid_parameters = [
        {"interval": "daily"},
        {"periods": 0},
        {"periods": -1},
        {"periods": 100},
        {"as_of": "invalid-date"},
        {"as_of": "0001-01-01"}
    ]

    for params in invalid_parameters:

        response = client.get(
            "/api/v1/analytics/trends",
            params=params
        )

        assert response.status_code == 422

def test_category_performance(client, db):

    response = client.get(
        "/api/v1/analytics/categories"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["group_by"] == "category"
    assert data["total_applications"] == 50

    applications = db.scalars(
        select(Application)
    ).all()

    expected_counts = {}

    for application in applications:

        category = (
            (application.job.category or "")
            .strip()
            or "Uncategorized"
        )

        expected_counts[category] = (
            expected_counts.get(category, 0) + 1
        )

    actual_counts = {

        group["name"]: group["total_applications"]

        for group in data["groups"]
    }

    assert actual_counts == expected_counts

    for group in data["groups"]:

        assert group["company_id"] is None

        assert group["small_sample"] == (
            group["total_applications"] < 5
        )

        assert group["interview_rate"] == round(

            group["interviewed_applications"]
            / group["total_applications"] * 100,

            2
        ) 
def test_company_performance(client, db):

    response = client.get(
        "/api/v1/analytics/companies"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["group_by"] == "company"
    assert data["total_applications"] == 50

    applications = db.scalars(
        select(Application)
    ).all()

    expected_counts = {}

    for application in applications:

        company_id = application.job.company_id

        expected_counts[company_id] = (
            expected_counts.get(company_id, 0) + 1
        )

    actual_counts = {

        group["company_id"]: group["total_applications"]

        for group in data["groups"]
    }

    assert actual_counts == expected_counts

    overview = client.get(
        "/api/v1/analytics/overview"
    ).json()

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

    for group in data["groups"]:

        company = db.get(
            Company,
            group["company_id"]
        )

        assert group["name"] == company.name

def test_uncategorized_performance(client, db):

    job_ids = db.scalars(

        select(Application.job_id)
        .order_by(Application.id)
        .limit(2)

    ).all()

    db.execute(

        update(Job)

        .where(Job.id == job_ids[0])

        .values(category=None)
    )

    db.execute(

        update(Job)

        .where(Job.id == job_ids[1])

        .values(category="   ")
    )

    db.commit()

    response = client.get(
        "/api/v1/analytics/categories"
    )

    assert response.status_code == 200

    groups = {

        group["name"]: group

        for group in response.json()["groups"]
    }

    assert "Uncategorized" in groups

    assert (
        groups["Uncategorized"]["total_applications"]
        >= 2
    )

    assert (
        response.json()["total_applications"]
        == 50
    )

def test_performance_no_double_counting(client, db):

    application = db.scalars(
        select(Application)
    ).first()

    application_id = application.id
    applied_at = application.applied_at

    # Keep only one application in the test database.
    db.execute(delete(FollowUp))
    db.execute(delete(ApplicationEvent))

    db.execute(

        delete(Application)

        .where(
            Application.id != application_id
        )
    )

    S = ApplicationStatus

    application.status = S.ACCEPTED

    history = [

        (None, S.APPLIED, 0),

        (S.APPLIED, S.SCREENING, 2),

        (S.SCREENING, S.INTERVIEW, 4),

        (S.INTERVIEW, S.ASSESSMENT, 5),

        (S.ASSESSMENT, S.INTERVIEW, 7),

        (S.INTERVIEW, S.OFFER, 10),

        (S.OFFER, S.ACCEPTED, 12)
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

    for endpoint in (
        "categories",
        "companies"
    ):

        response = client.get(
            f"/api/v1/analytics/{endpoint}"
        )

        assert response.status_code == 200

        data = response.json()

        assert data["total_applications"] == 1

        assert len(data["groups"]) == 1

        group = data["groups"][0]

        assert group["total_applications"] == 1

        assert group["active_applications"] == 0

        assert group["responded_applications"] == 1

        assert group["interviewed_applications"] == 1

        assert group["offered_applications"] == 1

        assert group["accepted_applications"] == 1

        assert group["response_rate"] == 100.0

        assert group["interview_rate"] == 100.0

        assert group["offer_rate"] == 100.0

        assert group["acceptance_rate"] == 100.0

        assert group["small_sample"] is True

def test_performance_empty_and_missing_history(
    client, db
):

    # Remove history but retain application records.
    db.execute(delete(ApplicationEvent))

    db.commit()

    for endpoint in (
        "categories",
        "companies"
    ):

        response = client.get(
            f"/api/v1/analytics/{endpoint}"
        )

        assert response.status_code == 200

        data = response.json()

        assert data["total_applications"] == 50

        for group in data["groups"]:

            assert group["responded_applications"] == 0

            assert group["interviewed_applications"] == 0

            assert group["offered_applications"] == 0

            assert group["accepted_applications"] == 0

            assert group["response_rate"] == 0.0

            assert group["interview_rate"] == 0.0

            assert group["offer_rate"] == 0.0

            assert group["acceptance_rate"] == 0.0

    # Remove applications from the isolated test DB.
    db.execute(delete(FollowUp))
    db.execute(delete(Application))

    db.commit()

    for endpoint in (
        "categories",
        "companies"
    ):

        response = client.get(
            f"/api/v1/analytics/{endpoint}"
        )

        assert response.status_code == 200

        data = response.json()

        assert data["total_applications"] == 0

        assert data["groups"] == []

def test_resume_performance(client, db):

    response = client.get(
        "/api/v1/analytics/resumes"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["group_by"] == "resume"
    assert data["total_applications"] == 50

    applications = db.scalars(
        select(Application)
    ).all()

    expected_counts = {}

    for application in applications:

        name = (
            (application.resume_version or "")
            .strip()
            or "Not specified"
        )

        expected_counts[name] = (
            expected_counts.get(name, 0) + 1
        )

    actual_counts = {
        group["name"]: group["total_applications"]
        for group in data["groups"]
    }

    assert actual_counts == expected_counts

    for group in data["groups"]:

        assert group["company_id"] is None

        assert group["small_sample"] == (
            group["total_applications"] < 5
        )

def test_resume_performance_metrics(client):

    response = client.get(
        "/api/v1/analytics/resumes"
    )

    assert response.status_code == 200

    data = response.json()

    overview = client.get(
        "/api/v1/analytics/overview"
    ).json()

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

    conversions = client.get(
        "/api/v1/analytics/conversions"
    ).json()

    accepted = next(
        stage["count"]
        for stage in conversions["stages"]
        if stage["stage"] == "accepted"
    )

    assert sum(
        group["accepted_applications"]
        for group in data["groups"]
    ) == accepted

    rate_fields = {
        "response_rate": "responded_applications",
        "interview_rate": "interviewed_applications",
        "offer_rate": "offered_applications",
        "acceptance_rate": "accepted_applications"
    }

    for group in data["groups"]:

        for rate, count in rate_fields.items():

            expected = round(
                group[count]
                / group["total_applications"] * 100,
                2
            )

            assert group[rate] == expected

def test_missing_resume_versions(client, db):

    application_ids = db.scalars(
        select(Application.id)
        .order_by(Application.id)
        .limit(3)
    ).all()

    values = [
        None,
        "",
        "   "
    ]

    for application_id, version in zip(
        application_ids, values
    ):

        db.execute(
            update(Application)
            .where(
                Application.id == application_id
            )
            .values(resume_version=version)
        )

    db.commit()

    response = client.get(
        "/api/v1/analytics/resumes"
    )

    assert response.status_code == 200

    data = response.json()

    groups = {
        group["name"]: group
        for group in data["groups"]
    }

    assert "Not specified" in groups

    assert (
        groups["Not specified"]["total_applications"]
        >= 3
    )

    assert data["total_applications"] == 50

def test_resume_performance_no_double_counting(
    client, db
):

    event = db.scalars(
        select(ApplicationEvent)
        .join(
            Application,
            Application.id
            == ApplicationEvent.application_id
        )
        .where(
            ApplicationEvent.new_status
            == ApplicationStatus.INTERVIEW,

            ApplicationEvent.event_at
            >= Application.applied_at
        )
    ).first()

    assert event is not None

    before = client.get(
        "/api/v1/analytics/resumes"
    ).json()

    # Simulate a duplicate interview event.
    db.add(
        ApplicationEvent(
            application_id=event.application_id,
            old_status=event.old_status,
            new_status=event.new_status,
            event_at=event.event_at,
            source="manual",
            notes="Duplicate interview event for testing"
        )
    )

    db.commit()

    after = client.get(
        "/api/v1/analytics/resumes"
    ).json()

    assert before == after

def test_resume_performance_empty_data(client, db):

    # Remove history from the isolated test database.
    db.execute(delete(ApplicationEvent))
    db.commit()

    response = client.get(
        "/api/v1/analytics/resumes"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_applications"] == 50

    for group in data["groups"]:

        assert group["responded_applications"] == 0
        assert group["interviewed_applications"] == 0
        assert group["offered_applications"] == 0
        assert group["accepted_applications"] == 0

        assert group["response_rate"] == 0.0
        assert group["interview_rate"] == 0.0
        assert group["offer_rate"] == 0.0
        assert group["acceptance_rate"] == 0.0

    # Remove remaining application records.
    db.execute(delete(FollowUp))
    db.execute(delete(Application))
    db.commit()

    response = client.get(
        "/api/v1/analytics/resumes"
    )

    assert response.status_code == 200

    assert response.json() == {
        "group_by": "resume",
        "total_applications": 0,
        "groups": []
    }

def test_follow_up_workload(client, db):

    db.execute(delete(FollowUp))

    application_id = db.scalar(
        select(Application.id)
        .order_by(Application.id)
        .limit(1)
    )

    records = [
        ("Overdue task", datetime(2026, 12, 1, 5, 59), False),
        ("Today start", datetime(2026, 12, 1, 6, 0), False),
        ("Today end", datetime(2026, 12, 2, 5, 59), False),
        ("Upcoming task", datetime(2026, 12, 2, 6, 0), False),
        ("Completed task", datetime(2026, 11, 30), True)
    ]

    for task, due_at, completed in records:

        db.add(
            FollowUp(
                application_id=application_id,
                task=task,
                due_at=due_at,
                completed=completed,
                completed_at=(
                    datetime(2026, 12, 1)
                    if completed else None
                )
            )
        )

    db.commit()

    response = client.get(
        "/api/v1/analytics/follow-ups",
        params={
            "as_of": "2026-12-01",
            "timezone_name": "America/Chicago"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_follow_ups"] == 5
    assert data["pending"] == 4
    assert data["completed"] == 1

    assert data["overdue"] == 1
    assert data["due_today"] == 2
    assert data["upcoming"] == 1

    assert [
        action["urgency"]
        for action in data["actions"]
    ] == [
        "overdue",
        "today",
        "today",
        "upcoming"
    ]

    assert all(
        action["job_title"]
        and action["company_name"]
        for action in data["actions"]
    )

def test_follow_up_daylight_saving():

    zone = ZoneInfo("America/Chicago")

    # Spring: 23-hour day.
    start, end = get_local_day_boundaries(
        date(2026, 3, 8),
        zone
    )

    assert start == datetime(2026, 3, 8, 6)
    assert end == datetime(2026, 3, 9, 5)

    assert end - start == timedelta(hours=23)

    # Fall: 25-hour day.
    start, end = get_local_day_boundaries(
        date(2026, 11, 1),
        zone
    )

    assert start == datetime(2026, 11, 1, 5)
    assert end == datetime(2026, 11, 2, 6)

    assert end - start == timedelta(hours=25)

def test_follow_up_action_limit(client):

    url = "/api/v1/analytics/follow-ups"

    full = client.get(
        url,
        params={
            "limit": 100,
            "as_of": "2026-12-01"
        }
    )

    limited = client.get(
        url,
        params={
            "limit": 3,
            "as_of": "2026-12-01"
        }
    )

    assert full.status_code == 200
    assert limited.status_code == 200

    full_data = full.json()
    limited_data = limited.json()

    assert len(limited_data["actions"]) == 3

    assert limited_data["actions"] == (
        full_data["actions"][:3]
    )

    for field in (
        "total_follow_ups",
        "pending",
        "completed",
        "overdue",
        "due_today",
        "upcoming"
    ):

        assert limited_data[field] == full_data[field]

    due_dates = [
        datetime.fromisoformat(action["due_at"])
        for action in full_data["actions"]
    ]

    assert due_dates == sorted(due_dates)

def test_empty_follow_up_workload(client, db):

    db.execute(delete(FollowUp))
    db.commit()

    response = client.get(
        "/api/v1/analytics/follow-ups",
        params={"as_of": "2026-12-01"}
    )

    assert response.status_code == 200

    data = response.json()

    for field in (
        "total_follow_ups",
        "pending",
        "completed",
        "overdue",
        "due_today",
        "upcoming"
    ):

        assert data[field] == 0

    assert data["actions"] == []

    assert data["timezone"] == "America/Chicago"

def test_invalid_follow_up_analytics_parameters(
    client
):

    invalid_parameters = [
        {"timezone_name": "Invalid/Zone"},
        {"timezone_name": ""},
        {"limit": 0},
        {"limit": 101},
        {"as_of": "invalid-date"},
        {"as_of": "0001-01-01"}
    ]

    for params in invalid_parameters:

        response = client.get(
            "/api/v1/analytics/follow-ups",
            params=params
        )

        assert response.status_code == 422