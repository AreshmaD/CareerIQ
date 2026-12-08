from dataclasses import replace

import pytest

from sqlalchemy import (
    create_engine,
    func,
    select,
)

from sqlalchemy.orm import Session

from app.email_models import ImportedEmail

from app.integrations.synthetic_email import (
    SyntheticEmailProvider,
)

from app.services.email_ingestion import (
    EmailIngestionError,
    EmailIdentityConflict,
    build_content_hash,
    ingest_emails,
)


@pytest.fixture
def db():

    engine = create_engine(
        "sqlite:///:memory:"
    )

    ImportedEmail.__table__.create(
        bind=engine
    )

    with Session(engine) as session:

        yield session

    engine.dispose()


class FixedProvider:

    def __init__(self, messages):

        self.messages = messages

    def list_messages(self, *, limit=100):

        return self.messages[:limit]


def count_emails(db):

    return db.scalar(
        select(func.count())
        .select_from(ImportedEmail)
    )


def sample_message():

    return SyntheticEmailProvider().list_messages(
        limit=1
    )[0]


def test_first_ingestion(db):

    result = ingest_emails(
        db,
        SyntheticEmailProvider(),
    )

    assert result.received == 120
    assert result.inserted == 120
    assert result.duplicates == 0

    assert count_emails(db) == 120


def test_repeated_ingestion(db):

    provider = SyntheticEmailProvider()

    ingest_emails(db, provider)

    result = ingest_emails(
        db,
        provider,
    )

    assert result.received == 120
    assert result.inserted == 0
    assert result.duplicates == 120

    assert count_emails(db) == 120


def test_partial_then_full_ingestion(db):

    provider = SyntheticEmailProvider()

    first = ingest_emails(
        db,
        provider,
        limit=20,
    )

    second = ingest_emails(
        db,
        provider,
        limit=120,
    )

    assert first.inserted == 20
    assert second.inserted == 100
    assert second.duplicates == 20

    assert count_emails(db) == 120


def test_duplicate_within_batch(db):

    message = sample_message()

    provider = FixedProvider(
        [message, message]
    )

    result = ingest_emails(
        db,
        provider,
    )

    assert result.received == 2
    assert result.inserted == 1
    assert result.duplicates == 1

    assert count_emails(db) == 1


def test_content_hash_is_reproducible():

    message = sample_message()

    assert (
        build_content_hash(message)
        == build_content_hash(message)
    )


def test_modified_content_changes_hash():

    message = sample_message()

    modified = replace(
        message,
        body="Changed synthetic content.",
    )

    assert (
        build_content_hash(message)
        != build_content_hash(modified)
    )


def test_conflict_rolls_back_batch(db):

    original = sample_message()

    ingest_emails(
        db,
        FixedProvider([original]),
    )

    new_message = replace(
        original,
        message_id="new-test-message",
    )

    conflicting = replace(
        original,
        body="Conflicting synthetic content.",
    )

    with pytest.raises(EmailIdentityConflict):

        ingest_emails(
            db,
            FixedProvider(
                [new_message, conflicting]
            ),
        )

    assert count_emails(db) == 1

    stored = db.scalar(
        select(ImportedEmail)
    )

    assert stored.body == original.body


@pytest.mark.parametrize(
    "changes",
    [
        {"provider": "gmail"},
        {"provider": "outlook"},
        {"mailbox_id": "personal"},
        {"sender": "person@real-domain.invalid"},
        {"body": ""},
        {"subject": ""},
        {"message_id": ""},
        {"body": "x" * 100_001},
    ],
)
def test_invalid_message_rejected(db, changes):

    invalid = replace(
        sample_message(),
        **changes,
    )

    with pytest.raises(EmailIngestionError):

        ingest_emails(
            db,
            FixedProvider([invalid]),
        )

    assert count_emails(db) == 0


def test_naive_timestamp_rejected(db):

    message = sample_message()

    invalid = replace(
        message,
        received_at=message.received_at.replace(
            tzinfo=None
        ),
    )

    with pytest.raises(EmailIngestionError):

        ingest_emails(
            db,
            FixedProvider([invalid]),
        )

    assert count_emails(db) == 0


def test_validation_failure_writes_nothing(db):

    valid = sample_message()

    invalid = replace(
        valid,
        message_id="invalid-message",
        body="",
    )

    with pytest.raises(EmailIngestionError):

        ingest_emails(
            db,
            FixedProvider([valid, invalid]),
        )

    assert count_emails(db) == 0


@pytest.mark.parametrize(
    "limit",
    [0, -1, 201, True, 1.5, "10"],
)
def test_invalid_limit(db, limit):

    with pytest.raises(EmailIngestionError):

        ingest_emails(
            db,
            SyntheticEmailProvider(),
            limit=limit,
        )


def test_ground_truth_not_stored(db):

    ingest_emails(
        db,
        SyntheticEmailProvider(),
        limit=1,
    )

    stored = db.scalar(
        select(ImportedEmail)
    )

    assert not hasattr(
        stored,
        "expected_label",
    )


def test_existing_transaction_rejected(db):

    count_emails(db)

    with pytest.raises(EmailIngestionError):

        ingest_emails(
            db,
            SyntheticEmailProvider(),
        )

    db.rollback()

    assert count_emails(db) == 0
