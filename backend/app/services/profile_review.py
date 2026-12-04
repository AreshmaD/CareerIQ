import hashlib
import json

from typing import Literal

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.profile_review_models import ProfileReview

from app.services.resume_profile import (
    ProfileStateError,
    get_current_resume_profile,
)

from app.services.job_profile import (
    JobProfileStateError,
    get_current_job_profile,
)


ProfileType = Literal["resume", "job"]


class ReviewStateError(Exception):

    def __init__(self, code: str, message: str):

        self.code = code
        self.message = message

        super().__init__(message)


# ================================================
# LOAD CURRENT PROFILE
# ================================================

def load_current_profile(
    db: Session,
    profile_type: ProfileType,
    source_id: int,
):

    try:

        if profile_type == "resume":
            return get_current_resume_profile(
                db,
                source_id,
            )

        if profile_type == "job":
            return get_current_job_profile(
                db,
                source_id,
            )

    except (
        ProfileStateError,
        JobProfileStateError,
    ) as exc:

        raise ReviewStateError(
            exc.code,
            str(exc),
        ) from exc

    raise ReviewStateError(
        "invalid_profile_type",
        "Unsupported profile type.",
    )


# ================================================
# PROFILE FINGERPRINT
# ================================================

def build_profile_fingerprint(
    profile_type: ProfileType,
    source_id: int,
    record,
) -> str:

    payload = {
        "profile_type": profile_type,
        "source_id": source_id,
        "profile_id": record.id,
        "cache_key": record.cache_key,
        "parsed_at": str(record.parsed_at),
        "profile": record.profile_json,
        "verification": record.verification_json,
        "verification_status": (
            record.verification_status
        ),
    }

    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


# ================================================
# LOOK UP AN EXISTING REVIEW
# ================================================

def find_review(
    db: Session,
    profile_type: ProfileType,
    source_id: int,
    fingerprint: str,
):

    statement = select(ProfileReview).where(
        ProfileReview.profile_type == profile_type,
        ProfileReview.source_id == source_id,
        ProfileReview.profile_fingerprint
        == fingerprint,
    )

    return db.execute(
        statement
    ).scalar_one_or_none()


def serialize_review(review: ProfileReview):

    return {
        "id": review.id,
        "profile_type": review.profile_type,
        "source_id": review.source_id,
        "profile_id": review.profile_id,
        "profile_fingerprint": (
            review.profile_fingerprint
        ),
        "verification_status": (
            review.verification_status
        ),
        "notes": review.notes,
        "reviewed_at": review.reviewed_at,
    }


# ================================================
# CURRENT REVIEW STATUS
# ================================================

def get_review_status(
    db: Session,
    profile_type: ProfileType,
    source_id: int,
):

    record = load_current_profile(
        db,
        profile_type,
        source_id,
    )

    fingerprint = build_profile_fingerprint(
        profile_type,
        source_id,
        record,
    )

    review = find_review(
        db,
        profile_type,
        source_id,
        fingerprint,
    )

    verification_status = (
        record.verification_status
    )

    if verification_status == "ok":

        review_status = "not_required"

    elif verification_status == "review_required":

        review_status = (
            "acknowledged"
            if review is not None
            else "pending"
        )

    else:

        review_status = "blocked"

    return {
        "profile_type": profile_type,
        "source_id": source_id,
        "profile_id": record.id,
        "profile_fingerprint": fingerprint,
        "verification_status": verification_status,
        "human_review_status": review_status,
        "issues": record.verification_json.get(
            "issues",
            [],
        ),
        "review": (
            serialize_review(review)
            if review is not None
            else None
        ),
        "automatic_matching_allowed": False,
    }


# ================================================
# ACKNOWLEDGE REVIEW
# ================================================

def acknowledge_review(
    db: Session,
    profile_type: ProfileType,
    source_id: int,
    expected_fingerprint: str,
    acknowledged: bool,
    notes: str | None = None,
):

    if acknowledged is not True:

        raise ReviewStateError(
            "acknowledgement_required",
            "Explicit acknowledgement is required.",
        )

    current = get_review_status(
        db,
        profile_type,
        source_id,
    )

    if (
        current["profile_fingerprint"]
        != expected_fingerprint
    ):

        raise ReviewStateError(
            "profile_changed",
            "The profile changed. "
            "Refresh and review it again.",
        )

    if (
        current["verification_status"]
        != "review_required"
    ):

        raise ReviewStateError(
            "review_not_available",
            "This profile does not require "
            "human acknowledgement.",
        )

    # Repeated requests must not create
    # duplicate reviews or overwrite history.

    if current["review"] is not None:
        return current

    clean_notes = (
        notes.strip()
        if notes
        else None
    )

    if clean_notes and len(clean_notes) > 1000:

        raise ReviewStateError(
            "notes_too_long",
            "Review notes cannot exceed "
            "1000 characters.",
        )

    statement = insert(ProfileReview).values(
        profile_type=profile_type,
        source_id=source_id,
        profile_id=current["profile_id"],
        profile_fingerprint=expected_fingerprint,
        verification_status=(
            current["verification_status"]
        ),
        notes=clean_notes or None,
    )

    statement = statement.on_conflict_do_nothing(
        index_elements=[
            "profile_type",
            "source_id",
            "profile_fingerprint",
        ]
    )

    try:

        db.execute(statement)
        db.commit()

    except Exception:

        db.rollback()
        raise

    result = get_review_status(
        db,
        profile_type,
        source_id,
    )

    if (
        result["profile_fingerprint"]
        != expected_fingerprint
    ):

        raise ReviewStateError(
            "profile_changed",
            "The profile changed during review. "
            "Refresh and review the new profile.",
        )

    return result


# ================================================
# REVIEW HISTORY
# ================================================

def get_review_history(
    db: Session,
    profile_type: ProfileType,
    source_id: int,
):

    statement = (
        select(ProfileReview)
        .where(
            ProfileReview.profile_type
            == profile_type,
            ProfileReview.source_id
            == source_id,
        )
        .order_by(
            ProfileReview.id.desc()
        )
    )

    reviews = db.execute(
        statement
    ).scalars().all()

    return [
        serialize_review(review)
        for review in reviews
    ]