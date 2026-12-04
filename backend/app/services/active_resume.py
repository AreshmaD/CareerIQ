from sqlalchemy import delete, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.models import (
    ActiveResumeSelection,
    ResumeDocument,
)

from app.services.profile_readiness import (
    ProfileReadiness,
    get_resume_readiness,
)


ACTIVE_RESUME_SELECTION_VERSION = "1.0"

SELECTION_ID = 1


class ActiveResumeStateError(ValueError):

    def __init__(self, code: str, message: str):

        self.code = code

        super().__init__(message)


# ==================================================
# 1. GET ACTIVE RESUME
# ==================================================


def get_active_resume_id(
    db: Session,
) -> int | None:

    statement = select(
        ActiveResumeSelection.resume_id
    ).where(
        ActiveResumeSelection.id == SELECTION_ID
    )

    return db.execute(
        statement
    ).scalar_one_or_none()


# ==================================================
# 2. SELECT ACTIVE RESUME
# ==================================================


def set_active_resume(
    db: Session,
    resume_id: int,
) -> int:

    resume = db.get(
        ResumeDocument,
        resume_id,
    )

    if resume is None:

        raise ActiveResumeStateError(
            "resume_not_found",
            "The selected resume does not exist.",
        )

    # SQLite upsert ensures that switching resumes
    # never creates multiple active selections.

    statement = insert(
        ActiveResumeSelection
    ).values(
        id=SELECTION_ID,
        resume_id=resume_id,
    )

    statement = statement.on_conflict_do_update(
        index_elements=[
            ActiveResumeSelection.id
        ],
        set_={
            "resume_id": resume_id,
        },
    )

    try:

        db.execute(statement)

        db.commit()

    except Exception:

        db.rollback()

        raise

    return resume_id


# ==================================================
# 3. CLEAR ACTIVE RESUME
# ==================================================


def clear_active_resume(
    db: Session,
) -> None:

    statement = delete(
        ActiveResumeSelection
    ).where(
        ActiveResumeSelection.id == SELECTION_ID
    )

    try:

        db.execute(statement)

        db.commit()

    except Exception:

        db.rollback()

        raise


# ==================================================
# 4. GET ACTIVE RESUME READINESS
# ==================================================


def get_active_resume_readiness(
    db: Session,
) -> ProfileReadiness | None:

    resume_id = get_active_resume_id(db)

    if resume_id is None:

        return None

    return get_resume_readiness(
        db,
        resume_id,
    )