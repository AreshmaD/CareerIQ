import hashlib
import json

from pathlib import Path

from sqlalchemy import select, text

from app.email_models import utc_now
from app.email_approval_models import EmailApproval

from app.ai.email_classifier import detect_known_injection

from app.services.email_intelligence import (
    load_message,
    build_cache_key,
    find_cached_result,
)

from app.services.email_application_matching import (
    evaluate_email_match,
    load_application_candidates,
)


APPROVAL_VERSION = "1.0"


PROPOSED_INTENTS = {
    "application_confirmation": "confirm_submission",
    "interview_invitation": "record_interview",
    "assessment_invitation": "record_assessment",
    "rejection": "record_rejection",
    "offer": "record_offer",
    "withdrawal_confirmation": "record_withdrawal",
}


class EmailApprovalError(RuntimeError):
    pass


def ensure_clean_session(db):

    if (
        db.in_transaction()
        or db.new
        or db.dirty
        or db.deleted
    ):
        raise EmailApprovalError(
            "Approval requires a clean database session."
        )


def ensure_demo_database(db):

    engine = db.get_bind()

    expected = (
        Path(__file__).resolve().parents[2]
        / "data/demo/careeriq_demo.db"
    ).resolve()

    database = engine.url.database

    if engine.dialect.name != "sqlite":
        raise EmailApprovalError(
            "Only SQLite demo databases are supported."
        )

    if database == ":memory:":
        return

    if not database or Path(database).resolve() != expected:
        raise EmailApprovalError(
            "Approval is restricted to the demo database."
        )


def build_proposal_key(snapshot):

    serialized = json.dumps(
        snapshot,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def current_snapshot(db, email_id):

    message, content_hash = load_message(
        db,
        email_id,
    )

    if detect_known_injection(message):
        raise EmailApprovalError(
            "Security-flagged email cannot create a proposal."
        )

    cache_key = build_cache_key(
        email_id,
        content_hash,
    )

    intelligence = find_cached_result(
        db,
        cache_key,
    )

    if intelligence is None:
        raise EmailApprovalError(
            "Current email analysis is required."
        )

    if (
        intelligence.email_id != email_id
        or intelligence.content_hash != content_hash
        or intelligence.security_flag
    ):
        raise EmailApprovalError(
            "Email intelligence is invalid or security-flagged."
        )

    result = intelligence.result_json

    if (
        result.get("review_required") is not True
        or result.get("automatic_action_allowed") is not False
    ):
        raise EmailApprovalError(
            "Invalid intelligence safety settings."
        )

    category = result["classification"]["category"]

    if category != intelligence.category:
        raise EmailApprovalError(
            "Classification record is inconsistent."
        )

    if category not in PROPOSED_INTENTS:
        raise EmailApprovalError(
            "This email category requires manual review."
        )

    matching = evaluate_email_match(
        message,
        result,
        load_application_candidates(db),
    )

    if matching["status"] != "unique_match":
        raise EmailApprovalError(
            "A unique application match is required."
        )

    candidate = matching["candidates"][0]

    return {
        "email_id": email_id,
        "intelligence_id": intelligence.id,
        "intelligence_cache_key": cache_key,
        "content_hash": content_hash,
        "application_id": candidate["application_id"],
        "company": candidate["company"],
        "job_title": candidate["job_title"],
        "category": category,
        "proposed_intent": PROPOSED_INTENTS[category],
        "evidence": result["classification"]["evidence"],
        "matching_version": matching["matching_version"],
        "approval_version": APPROVAL_VERSION,
        "automatic_action_allowed": False,
    }


def serialize_proposal(record):

    return {
        "id": record.id,
        "email_id": record.email_id,
        "application_id": record.application_id,
        "proposal_key": record.proposal_key,
        "proposal": record.proposal_json,
        "status": record.status,
        "decision_note": record.decision_note,
        "created_at": record.created_at.isoformat() + "Z",
        "decided_at": (
            record.decided_at.isoformat() + "Z"
            if record.decided_at is not None
            else None
        ),
        "application_updated": False,
    }


def create_proposal(db, email_id):

    if type(email_id) is not int or email_id <= 0:
        raise EmailApprovalError("Invalid email ID.")

    ensure_demo_database(db)
    ensure_clean_session(db)

    try:

        db.execute(text("BEGIN IMMEDIATE"))

        existing = db.scalar(
            select(EmailApproval).where(
                EmailApproval.email_id == email_id
            )
        )

        if existing is not None:

            if existing.status == "pending":

                snapshot = current_snapshot(db, email_id)

                if (
                    build_proposal_key(snapshot)
                    != existing.proposal_key
                ):
                    raise EmailApprovalError(
                        "Existing proposal is stale."
                    )

            response = serialize_proposal(existing)

            db.commit()
            return response

        snapshot = current_snapshot(
            db,
            email_id,
        )

        record = EmailApproval(
            email_id=email_id,
            intelligence_id=snapshot["intelligence_id"],
            application_id=snapshot["application_id"],
            proposal_key=build_proposal_key(snapshot),
            proposal_json=snapshot,
            status="pending",
        )

        db.add(record)
        db.flush()

        response = serialize_proposal(record)

        db.commit()

        return response

    except Exception:

        db.rollback()
        raise


def list_proposals(db, status=None):

    if status not in {
        None,
        "pending",
        "approved",
        "rejected",
    }:
        raise EmailApprovalError("Invalid approval status.")

    ensure_demo_database(db)
    ensure_clean_session(db)

    try:

        statement = select(EmailApproval).order_by(
            EmailApproval.id.desc()
        )

        if status is not None:
            statement = statement.where(
                EmailApproval.status == status
            )

        return [
            serialize_proposal(record)
            for record in db.scalars(statement)
        ]

    finally:

        db.rollback()


def decide_proposal(
    db,
    proposal_id,
    *,
    decision,
    expected_proposal_key,
    note=None,
):

    if type(proposal_id) is not int or proposal_id <= 0:
        raise EmailApprovalError("Invalid proposal ID.")

    if decision not in {"approved", "rejected"}:
        raise EmailApprovalError("Invalid decision.")

    if (
        not isinstance(expected_proposal_key, str)
        or len(expected_proposal_key) != 64
    ):
        raise EmailApprovalError("Invalid proposal key.")

    if note is not None and (
        not isinstance(note, str)
        or len(note) > 1000
    ):
        raise EmailApprovalError("Invalid decision note.")

    ensure_demo_database(db)
    ensure_clean_session(db)

    try:

        db.execute(text("BEGIN IMMEDIATE"))

        record = db.get(
            EmailApproval,
            proposal_id,
        )

        if record is None:
            raise EmailApprovalError("Proposal not found.")

        if (
            record.proposal_key != expected_proposal_key
            or build_proposal_key(record.proposal_json)
            != record.proposal_key
        ):
            raise EmailApprovalError(
                "Proposal fingerprint mismatch."
            )

        if (
            record.email_id != record.proposal_json["email_id"]
            or record.application_id
            != record.proposal_json["application_id"]
            or record.intelligence_id
            != record.proposal_json["intelligence_id"]
        ):
            raise EmailApprovalError(
                "Proposal record is inconsistent."
            )

        if record.status != "pending":

            if record.status != decision:
                raise EmailApprovalError(
                    "Proposal already has a final decision."
                )

            response = serialize_proposal(record)

            db.commit()
            return response

        if decision == "approved":

            snapshot = current_snapshot(
                db,
                record.email_id,
            )

            if (
                build_proposal_key(snapshot)
                != record.proposal_key
            ):
                raise EmailApprovalError(
                    "Proposal is stale. Approval blocked."
                )

        record.status = decision

        record.decision_note = (
            note.strip() if note else None
        )

        record.decided_at = utc_now()

        db.flush()

        response = serialize_proposal(record)

        db.commit()

        return response

    except Exception:

        db.rollback()
        raise
