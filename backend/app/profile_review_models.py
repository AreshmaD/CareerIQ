from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class ProfileReview(Base):
    __tablename__ = "profile_reviews"

    __table_args__ = (
        CheckConstraint(
            "profile_type IN ('resume', 'job')",
            name="ck_profile_review_type",
        ),
        UniqueConstraint(
            "profile_type",
            "source_id",
            "profile_fingerprint",
            name="uq_profile_review_snapshot",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    profile_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    source_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    profile_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    profile_fingerprint: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    verification_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )