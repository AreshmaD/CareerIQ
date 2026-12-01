from datetime import date

import pytest

from sqlalchemy import select, func, text
from sqlalchemy.exc import IntegrityError

from app.models import (
    Company,
    Job,
    Application,
    ApplicationEvent,
    FollowUp,
    ApplicationStatus,
)

from scripts import seed_database as seeder

# verifying records
def test_record_counts(db):

    expected = {
        Company: 20,
        Job: 100,
        Application: 50,
        ApplicationEvent: 149,
        FollowUp: 15,
    }

    for model, expected_count in expected.items():

        actual_count = db.scalar(
            select(func.count()).select_from(model)
        )

        assert actual_count == expected_count

# database integrity
def test_database_integrity(db):

    result = db.execute(
        text("PRAGMA integrity_check")
    ).scalar()

    assert result == "ok"

    violations = db.execute(
        text("PRAGMA foreign_key_check")
    ).all()

    assert violations == []

# preventing duplicate applications
def test_duplicate_application_prevention(db):

    existing = db.scalars(
        select(Application)
    ).first()

    duplicate = Application(
        job_id=existing.job_id,
        status=ApplicationStatus.APPLIED
    )

    db.add(duplicate)

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()

# application status history
def test_application_status_history(db):

    applications = db.scalars(
        select(Application)
    ).all()

    for application in applications:

        events = db.scalars(
            select(ApplicationEvent)
            .where(
                ApplicationEvent.application_id
                == application.id
            )
            .order_by(
                ApplicationEvent.event_at,
                ApplicationEvent.id
            )
        ).all()

        assert len(events) >= 1

        assert events[0].old_status is None

        assert (
            events[0].new_status
            == ApplicationStatus.APPLIED
        )

        assert (
            events[0].event_at
            == application.applied_at
        )

        assert (
            events[-1].new_status
            == application.status
        )

        for previous, current in zip(
            events, events[1:]
        ):

            assert (
                current.old_status
                == previous.new_status
            )

            assert (
                current.event_at
                > previous.event_at
            )

# validating salary
def test_salary_ranges(db):

    jobs = db.scalars(
        select(Job)
    ).all()

    for job in jobs:

        if job.salary_min is not None:
            assert job.salary_min >= 0

        if job.salary_max is not None:
            assert job.salary_max >= 0

        if (
            job.salary_min is not None
            and job.salary_max is not None
        ):
            assert (
                job.salary_min <= job.salary_max
            )

# application and jobs date 
def test_application_dates(db):

    applications = db.scalars(
        select(Application)
    ).all()

    for application in applications:

        job = application.job

        assert (
            application.applied_at
            >= job.posted_at
        )

        assert (
            application.applied_at
            <= job.deadline
        )

        assert (
            application.updated_at
            >= application.applied_at
        )

# follow-up reminders
def test_follow_up_consistency(db):

    follow_ups = db.scalars(
        select(FollowUp)
    ).all()

    for follow_up in follow_ups:

        assert (
            follow_up.due_at
            >= follow_up.created_at
        )

        if follow_up.completed:

            assert (
                follow_up.completed_at
                is not None
            )

            assert (
                follow_up.completed_at
                >= follow_up.created_at
            )

        else:
            assert follow_up.completed_at is None

# preventing duplicate seeding
def test_duplicate_seeding_protection(db):

    with pytest.raises(
        RuntimeError,
        match="Database already contains records"
    ):
        seeder.seed_database(
            date(2026, 12, 1)
        )

    count = db.scalar(
        select(func.count()).select_from(Job)
    )

    assert count == 100

# protecting the private database
def test_production_seeding_protection(
    db, monkeypatch
):

    monkeypatch.setattr(
        seeder, "APP_ENV", "production"
    )

    with pytest.raises(
        RuntimeError,
        match="only allowed in development"
    ):
        seeder.seed_database(
            date(2026, 12, 1)
        )