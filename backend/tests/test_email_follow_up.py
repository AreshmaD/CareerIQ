from datetime import datetime, timezone

import pytest

from app.services.email_follow_up import (
    build_follow_up,
)


RECEIVED_AT = datetime(
    2026, 12, 8,
    10, 0,
    tzinfo=timezone.utc,
)


def test_application_confirmation_reminder():

    result = build_follow_up(
        "application_confirmation",
        RECEIVED_AT,
    )

    assert result["suggested_due_date"] == "2026-12-15"
    assert result["priority"] == "normal"


def test_interview_reminder():

    result = build_follow_up(
        "interview_invitation",
        RECEIVED_AT,
    )

    assert result["suggested_due_date"] == "2026-12-09"
    assert result["priority"] == "high"


@pytest.mark.parametrize(
    "deadline_text",
    ["within seven days", "within 7 days"],
)
def test_assessment_deadline(deadline_text):

    result = build_follow_up(
        "assessment_invitation",
        RECEIVED_AT,
        {
            "assessment_deadline": {
                "value": deadline_text,
            }
        },
    )

    assert result["estimated_deadline"] == "2026-12-15"
    assert result["suggested_due_date"] == "2026-12-14"


def test_missing_assessment_deadline():

    result = build_follow_up(
        "assessment_invitation",
        RECEIVED_AT,
    )

    assert result["suggested_due_date"] is None
    assert result["estimated_deadline"] is None


def test_unrecognized_assessment_deadline():

    result = build_follow_up(
        "assessment_invitation",
        RECEIVED_AT,
        {
            "assessment_deadline": {
                "value": "next Friday",
            }
        },
    )

    assert result["suggested_due_date"] is None
    assert result["deadline_text"] == "next Friday"


def test_offer_reminder():

    result = build_follow_up(
        "offer",
        RECEIVED_AT,
    )

    assert result["priority"] == "high"
    assert result["estimated_deadline"] is None


@pytest.mark.parametrize(
    "category",
    [
        "rejection",
        "withdrawal_confirmation",
        "unrelated",
        "ambiguous",
        "prompt_injection",
        "recruiter_outreach",
        "status_update",
    ],
)
def test_unsupported_category(category):

    assert build_follow_up(
        category,
        RECEIVED_AT,
    ) is None


def test_human_review_required():

    result = build_follow_up(
        "interview_invitation",
        RECEIVED_AT,
    )

    assert result["review_required"] is True
    assert result["automatic_action_allowed"] is False
    assert result["follow_up_created"] is False


def test_past_suggested_date_flagged():

    result = build_follow_up(
        "interview_invitation",
        datetime(
            2020, 1, 1,
            tzinfo=timezone.utc,
        ),
    )

    assert result["suggested_date_in_past"] is True
