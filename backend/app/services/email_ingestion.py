import hashlib
import json

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.email_models import ImportedEmail

from app.integrations.email_provider import (
    EmailMessage,
    EmailProvider,
)


EMAIL_INGESTION_VERSION = "1.0"


class EmailIngestionError(ValueError):
    pass


class EmailIdentityConflict(EmailIngestionError):
    pass


@dataclass(frozen=True)
class IngestionResult:

    received: int
    inserted: int
    duplicates: int


def validate_limit(limit):

    if (
        type(limit) is not int
        or not 1 <= limit <= 200
    ):

        raise EmailIngestionError(
            "Limit must be an integer between 1 and 200."
        )


def validate_message(message):

    if not isinstance(message, EmailMessage):

        raise EmailIngestionError(
            "Invalid email message."
        )

    # Phase 5B privacy safeguard.
    # Live providers are deliberately disabled.

    if (
        message.provider != "synthetic"
        or message.mailbox_id != "demo"
    ):

        raise EmailIngestionError(
            "Only synthetic demo emails are supported."
        )

    fields = (
        ("provider", message.provider, 50),
        ("mailbox_id", message.mailbox_id, 255),
        ("message_id", message.message_id, 512),
        ("sender", message.sender, 320),
        ("subject", message.subject, 998),
        ("body", message.body, 100_000),
    )

    for name, value, maximum in fields:

        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > maximum
        ):

            raise EmailIngestionError(
                f"Invalid email field: {name}."
            )

    if not message.sender.endswith(".example"):

        raise EmailIngestionError(
            "Only synthetic sender addresses are allowed."
        )

    if (
        not isinstance(
            message.received_at,
            datetime,
        )
        or message.received_at.utcoffset() is None
    ):

        raise EmailIngestionError(
            "Email timestamp must include a timezone."
        )


def normalize_timestamp(timestamp):

    return timestamp.astimezone(
        timezone.utc
    ).replace(tzinfo=None)


def build_content_hash(message):

    payload = {
        "provider": message.provider,
        "mailbox_id": message.mailbox_id,
        "message_id": message.message_id,
        "sender": message.sender,
        "subject": message.subject,
        "body": message.body,
        "received_at": (
            normalize_timestamp(
                message.received_at
            ).isoformat(timespec="microseconds") + "Z"
        ),
    }

    serialized = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def ingest_emails(
    db: Session,
    provider: EmailProvider,
    *,
    limit: int = 120,
) -> IngestionResult:

    validate_limit(limit)

    if (
        db.in_transaction()
        or db.new
        or db.dirty
        or db.deleted
    ):

        raise EmailIngestionError(
            "Email ingestion requires a clean database session."
        )

    messages = provider.list_messages(
        limit=limit,
    )

    if (
        not isinstance(messages, list)
        or len(messages) > limit
    ):

        raise EmailIngestionError(
            "Invalid response from email provider."
        )

    # Validate the entire batch before writing.

    for message in messages:

        validate_message(message)

    inserted = 0
    duplicates = 0

    with db.begin():

        for message in messages:

            content_hash = build_content_hash(
                message
            )

            statement = insert(
                ImportedEmail
            ).values(
                provider=message.provider,
                mailbox_id=message.mailbox_id,
                message_id=message.message_id,
                sender=message.sender,
                subject=message.subject,
                body=message.body,
                received_at=normalize_timestamp(
                    message.received_at
                ),
                content_hash=content_hash,
            )

            statement = statement.on_conflict_do_nothing(
                index_elements=[
                    "provider",
                    "mailbox_id",
                    "message_id",
                ],
            )

            result = db.execute(statement)

            if result.rowcount == 1:

                inserted += 1

            else:

                existing_hash = db.execute(
                    select(
                        ImportedEmail.content_hash
                    ).where(
                        ImportedEmail.provider
                        == message.provider,

                        ImportedEmail.mailbox_id
                        == message.mailbox_id,

                        ImportedEmail.message_id
                        == message.message_id,
                    )
                ).scalar_one()

                if existing_hash != content_hash:

                    raise EmailIdentityConflict(
                        "Conflicting content for an existing "
                        "email identity."
                    )

                duplicates += 1

    return IngestionResult(
        received=len(messages),
        inserted=inserted,
        duplicates=duplicates,
    )
