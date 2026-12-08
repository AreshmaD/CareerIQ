import re

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models import Application
from app.email_approval_models import EmailApproval
from app.email_intelligence_models import EmailIntelligence

from app.services.email_action import normalize_status

from app.services.email_intelligence import load_message

from app.services.email_approval import (
    ensure_clean_session,
    ensure_demo_database,
    current_snapshot,
    build_proposal_key,
)


FOLLOW_UP_VERSION = "1.0"


FOLLOW_UP_RULES = {
    "application_confirmation": {
        "action": "Check application progress",
        "days": 7,
        "priority": "normal",
    },
    "interview_invitation": {
        "action": "Reply with availability and prepare for interview",
        "days": 1,
        "priority": "high",
    },
    "assessment_invitation": {
        "action": "Complete technical assessment",
        "days": None,
        "priority": "high",
    },
    "offer": {
        "action": "Review offer terms and prepare a response",
        "days": 1,
        "priority": "high",
    },
}


ALLOWED_STATUSES = {
    "application_confirmation": {"applied"},
    "interview_invitation": {
        "applied", "screening", "assessment", "interview"
    },
    "assessment_invitation": {
        "applied", "screening", "assessment", "interview"
    },
    "offer": {
        "applied", "screening", "assessment",
        "interview", "offer"
    },
}


class EmailFollowUpError(RuntimeError):
    pass


def extracted_value(extraction, field):

    value = (extraction or {}).get(field)

    if isinstance(value, dict):
        return value.get("value")

    return None


def build_follow_up(category, received_at, extraction=None):

    rule = FOLLOW_UP_RULES.get(category)

    if rule is None:
        return None

    received_date = received_at.astimezone(
        timezone.utc
    ).date()

    suggested_date = None
    deadline = None
    deadline_text = None

    date_source = "manual_review_required"

    if rule["days"] is not None:

        suggested_date = received_date + timedelta(
            days=rule["days"]
        )

        date_source = "recommended_schedule"

    if category == "assessment_invitation":

        deadline_text = extracted_value(
            extraction,
            "assessment_deadline",
        )

        if deadline_text:

            match = re.fullmatch(
                r"within\s+(\d{1,2}|seven)\s+days",
                deadline_text.strip().lower(),
            )

            if match:

                raw_days = match.group(1)

                days = (
                    7 if raw_days == "seven"
                    else int(raw_days)
                )

                if 1 <= days <= 90:

                    deadline = received_date + timedelta(
                        days=days
                    )

                    suggested_date = deadline - timedelta(
                        days=1
                    )

                    date_source = (
                        "estimated_from_email_received_date"
                    )

    if category == "offer":

        deadline_text = extracted_value(
            extraction,
            "offer_deadline",
        )

    today = datetime.now(timezone.utc).date()

    return {
        "action": rule["action"],
        "priority": rule["priority"],
        "suggested_due_date": (
            suggested_date.isoformat()
            if suggested_date else None
        ),
        "estimated_deadline": (
            deadline.isoformat()
            if deadline else None
        ),
        "deadline_text": deadline_text,
        "date_source": date_source,
        "suggested_date_in_past": (
            suggested_date < today
            if suggested_date else None
        ),
        "review_required": True,
        "automatic_action_allowed": False,
        "follow_up_created": False,
        "follow_up_version": FOLLOW_UP_VERSION,
    }


def recommend_follow_up(db, approval_id):

    if type(approval_id) is not int or approval_id <= 0:
        raise EmailFollowUpError("Invalid approval ID.")

    ensure_demo_database(db)
    ensure_clean_session(db)

    try:

        approval = db.get(
            EmailApproval,
            approval_id,
        )

        if approval is None:
            raise EmailFollowUpError("Approval not found.")

        if approval.status != "approved":
            raise EmailFollowUpError(
                "An approved proposal is required."
            )

        snapshot = current_snapshot(
            db,
            approval.email_id,
        )

        if (
            build_proposal_key(snapshot)
            != approval.proposal_key
            or build_proposal_key(approval.proposal_json)
            != approval.proposal_key
            or approval.application_id
            != snapshot["application_id"]
            or approval.intelligence_id
            != snapshot["intelligence_id"]
        ):
            raise EmailFollowUpError(
                "Approval is stale or inconsistent."
            )

        category = snapshot["category"]

        if category not in FOLLOW_UP_RULES:

            return {
                "status": "not_required",
                "approval_id": approval_id,
                "follow_up_created": False,
                "automatic_action_allowed": False,
            }

        status = db.scalar(
            select(Application.status).where(
                Application.id == approval.application_id
            )
        )

        if status is None:
            raise EmailFollowUpError(
                "Application no longer exists."
            )

        current_status = normalize_status(status)

        if current_status not in ALLOWED_STATUSES[category]:

            return {
                "status": "not_required",
                "reason": "Application has progressed or closed.",
                "approval_id": approval_id,
                "follow_up_created": False,
                "automatic_action_allowed": False,
            }

        intelligence = db.get(
            EmailIntelligence,
            approval.intelligence_id,
        )

        message, _ = load_message(
            db,
            approval.email_id,
        )

        recommendation = build_follow_up(
            category,
            message.received_at,
            intelligence.result_json.get("extraction"),
        )

        return {
            "status": "recommendation_available",
            "approval_id": approval.id,
            "application_id": approval.application_id,
            "company": snapshot["company"],
            "job_title": snapshot["job_title"],
            "category": category,
            "evidence": snapshot["evidence"],
            **recommendation,
        }

    finally:

        db.rollback()
