import json

import pytest

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.email_models import ImportedEmail
from app.email_intelligence_models import EmailIntelligence
from app.email_approval_models import EmailApproval

from app.ai.email_extraction_schemas import EmailExtraction

from app.integrations.synthetic_email import SyntheticEmailProvider

from app.services.email_ingestion import ingest_emails

from app.services.email_intelligence import (
    analyze_imported_email,
)

from app.services.email_approval import (
    create_proposal,
    list_proposals,
    decide_proposal,
    EmailApprovalError,
)


class FakeClassifier:

    def classify(self, message):

        return json.dumps({
            "category": "interview_invitation",
            "explanation": "Interview requested.",
            "evidence": [{
                "source": "subject",
                "quote": "Interview invitation",
            }],
        })


class FakeExtractor:

    def extract(self, message, category):

        payload = {
            name: None
            for name in EmailExtraction.model_fields
        }

        payload["company"] = {
            "value": "Cedarvale Analytics",
            "source": "body",
            "quote": "Cedarvale Analytics",
        }

        payload["job_title"] = {
            "value": "Data Analyst",
            "source": "subject",
            "quote": "Data Analyst",
        }

        return json.dumps(payload)


def get_email_id(db, message_id):

    email_id = db.scalar(
        select(ImportedEmail.id).where(
            ImportedEmail.message_id == message_id
        )
    )

    db.rollback()

    return email_id


@pytest.fixture
def db():

    engine = create_engine("sqlite:///:memory:")

    # Minimal application catalog for isolated matching tests.

    with engine.begin() as connection:

        connection.execute(text(
            "CREATE TABLE companies "
            "(id INTEGER PRIMARY KEY, name TEXT NOT NULL)"
        ))

        connection.execute(text(
            "CREATE TABLE jobs "
            "(id INTEGER PRIMARY KEY, "
            "company_id INTEGER NOT NULL, title TEXT NOT NULL)"
        ))

        connection.execute(text(
            "CREATE TABLE applications "
            "(id INTEGER PRIMARY KEY, "
            "job_id INTEGER NOT NULL, status TEXT NOT NULL)"
        ))

        connection.execute(text(
            "INSERT INTO companies VALUES "
            "(1, 'Cedarvale Analytics')"
        ))

        connection.execute(text(
            "INSERT INTO jobs VALUES "
            "(1, 1, 'Data Analyst')"
        ))

        connection.execute(text(
            "INSERT INTO applications VALUES "
            "(201, 1, 'applied')"
        ))

    ImportedEmail.__table__.create(engine)
    EmailIntelligence.__table__.create(engine)
    EmailApproval.__table__.create(engine)

    with Session(engine) as session:

        ingest_emails(
            session,
            SyntheticEmailProvider(),
        )

        email_id = get_email_id(
            session,
            "msg-0002",
        )

        analyze_imported_email(
            session,
            email_id,
            classification_client=FakeClassifier(),
            extraction_client=FakeExtractor(),
        )

        yield session

    engine.dispose()


def make_proposal(db):

    return create_proposal(
        db,
        get_email_id(db, "msg-0002"),
    )


def decide(db, proposal, decision):

    return decide_proposal(
        db,
        proposal["id"],
        decision=decision,
        expected_proposal_key=proposal["proposal_key"],
    )


def test_create_pending_proposal(db):

    result = make_proposal(db)

    assert result["status"] == "pending"
    assert result["application_id"] == 201

    assert result["proposal"]["proposed_intent"] == (
        "record_interview"
    )

    assert result["application_updated"] is False


def test_duplicate_proposal_prevented(db):

    first = make_proposal(db)
    second = make_proposal(db)

    assert first["id"] == second["id"]

    assert len(list_proposals(db)) == 1


def test_approve_without_updating_application(db):

    proposal = make_proposal(db)

    result = decide(db, proposal, "approved")

    assert result["status"] == "approved"
    assert result["decided_at"] is not None
    assert result["application_updated"] is False

    status = db.scalar(text(
        "SELECT status FROM applications WHERE id = 201"
    ))

    assert status == "applied"


def test_reject_proposal(db):

    result = decide(
        db,
        make_proposal(db),
        "rejected",
    )

    assert result["status"] == "rejected"
    assert result["application_updated"] is False


def test_wrong_proposal_key_rejected(db):

    proposal = make_proposal(db)

    with pytest.raises(
        EmailApprovalError,
        match="fingerprint",
    ):

        decide_proposal(
            db,
            proposal["id"],
            decision="approved",
            expected_proposal_key="0" * 64,
        )

    assert list_proposals(db)[0]["status"] == "pending"


def test_changed_application_blocks_approval(db):

    proposal = make_proposal(db)

    db.execute(text(
        "UPDATE jobs SET title = 'Data Engineer' "
        "WHERE id = 1"
    ))

    db.commit()

    with pytest.raises(EmailApprovalError):

        decide(db, proposal, "approved")

    assert list_proposals(db)[0]["status"] == "pending"


def test_multiple_matches_block_proposal(db):

    db.execute(text(
        "INSERT INTO applications VALUES "
        "(202, 1, 'applied')"
    ))

    db.commit()

    with pytest.raises(
        EmailApprovalError,
        match="unique application match",
    ):

        make_proposal(db)

    assert list_proposals(db) == []


def test_security_email_blocked(db):

    email_id = get_email_id(db, "msg-0012")

    with pytest.raises(
        EmailApprovalError,
        match="Security-flagged",
    ):

        create_proposal(db, email_id)

    assert list_proposals(db) == []


def test_missing_analysis_blocked(db):

    email_id = get_email_id(db, "msg-0003")

    with pytest.raises(
        EmailApprovalError,
        match="Current email analysis",
    ):

        create_proposal(db, email_id)


def test_final_decision_cannot_be_reversed(db):

    proposal = make_proposal(db)

    decide(db, proposal, "approved")

    with pytest.raises(
        EmailApprovalError,
        match="final decision",
    ):

        decide(db, proposal, "rejected")


def test_repeated_approval_idempotent(db):

    proposal = make_proposal(db)

    first = decide(db, proposal, "approved")
    second = decide(db, proposal, "approved")

    assert first["id"] == second["id"]
    assert first["decided_at"] == second["decided_at"]


def test_filter_proposals_by_status(db):

    proposal = make_proposal(db)

    assert len(list_proposals(db, "pending")) == 1

    decide(db, proposal, "approved")

    assert list_proposals(db, "pending") == []
    assert len(list_proposals(db, "approved")) == 1
