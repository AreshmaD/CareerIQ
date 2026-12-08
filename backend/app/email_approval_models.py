from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)

from app.models import Base
from app.email_models import ImportedEmail, utc_now
from app.email_intelligence_models import EmailIntelligence


class EmailApproval(Base):

    __tablename__ = "email_approvals"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="ck_email_approval_status",
        ),
    )

    id = Column(Integer, primary_key=True)

    email_id = Column(
        Integer,
        ForeignKey(
            "imported_emails.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        unique=True,
    )

    intelligence_id = Column(
        Integer,
        ForeignKey(
            "email_intelligence.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    application_id = Column(
        Integer,
        nullable=False,
        index=True,
    )

    proposal_key = Column(
        String(64),
        nullable=False,
        unique=True,
    )

    proposal_json = Column(
        JSON,
        nullable=False,
    )

    status = Column(
        String(20),
        default="pending",
        nullable=False,
        index=True,
    )

    decision_note = Column(
        Text,
        nullable=True,
    )

    created_at = Column(
        DateTime,
        default=utc_now,
        nullable=False,
    )

    decided_at = Column(
        DateTime,
        nullable=True,
    )
