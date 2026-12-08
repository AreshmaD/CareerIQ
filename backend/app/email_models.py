from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from app.models import Base


def utc_now():

    return datetime.now(
        timezone.utc
    ).replace(tzinfo=None)


class ImportedEmail(Base):

    __tablename__ = "imported_emails"

    __table_args__ = (
        UniqueConstraint(
            "provider",
            "mailbox_id",
            "message_id",
            name="uq_imported_email_identity",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    provider = Column(
        String(50),
        nullable=False,
    )

    mailbox_id = Column(
        String(255),
        nullable=False,
    )

    message_id = Column(
        String(512),
        nullable=False,
    )

    sender = Column(
        String(320),
        nullable=False,
    )

    subject = Column(
        String(998),
        nullable=False,
    )

    body = Column(
        Text,
        nullable=False,
    )

    received_at = Column(
        DateTime,
        nullable=False,
        index=True,
    )

    content_hash = Column(
        String(64),
        nullable=False,
    )

    imported_at = Column(
        DateTime,
        default=utc_now,
        nullable=False,
    )
