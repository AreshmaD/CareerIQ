from unittest.mock import Mock

import pytest

from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    ActiveResumeSelection,
    ResumeDocument,
)

from app.services import active_resume as service

from app.services.profile_readiness import (
    ProfileReadiness,
)


# ==================================================
# 1. ISOLATED TEST DATABASE
# ==================================================


@pytest.fixture
def db(tmp_path):

    engine = create_engine(
        f"sqlite:///{tmp_path / 'active_resume.db'}"
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):

        cursor = connection.cursor()

        cursor.execute("PRAGMA foreign_keys=ON")

        cursor.close()

    ResumeDocument.__table__.create(engine)

    ActiveResumeSelection.__table__.create(engine)

    with Session(engine) as session:

        for number in (1, 2):

            session.add(
                ResumeDocument(
                    id=number,
                    original_filename=f"resume_{number}.pdf",
                    storage_key=f"resume_{number}.pdf",
                    extension=".pdf",
                    content_type="application/pdf",
                    size_bytes=100,
                    sha256=str(number) * 64,
                )
            )

        session.commit()

        yield session

    engine.dispose()


# ==================================================
# 2. NO ACTIVE RESUME
# ==================================================


def test_no_active_resume(db):

    assert service.get_active_resume_id(db) is None

    assert (
        service.get_active_resume_readiness(db)
        is None
    )


# ==================================================
# 3. SELECT RESUME
# ==================================================


def test_select_resume(db):

    selected = service.set_active_resume(
        db,
        1,
    )

    assert selected == 1

    assert service.get_active_resume_id(db) == 1


# ==================================================
# 4. SWITCH RESUME
# ==================================================


def test_switch_resume(db):

    service.set_active_resume(db, 1)

    service.set_active_resume(db, 2)

    assert service.get_active_resume_id(db) == 2

    records = db.scalars(
        select(ActiveResumeSelection)
    ).all()

    assert len(records) == 1


# ==================================================
# 5. RESELECT SAME RESUME
# ==================================================


def test_select_same_resume(db):

    service.set_active_resume(db, 1)

    service.set_active_resume(db, 1)

    records = db.scalars(
        select(ActiveResumeSelection)
    ).all()

    assert len(records) == 1

    assert records[0].resume_id == 1


# ==================================================
# 6. INVALID RESUME
# ==================================================


def test_invalid_resume_preserves_selection(db):

    service.set_active_resume(db, 1)

    with pytest.raises(
        service.ActiveResumeStateError
    ) as error:

        service.set_active_resume(
            db,
            999,
        )

    assert error.value.code == "resume_not_found"

    assert service.get_active_resume_id(db) == 1


# ==================================================
# 7. CLEAR SELECTION
# ==================================================


def test_clear_selection(db):

    service.set_active_resume(db, 1)

    service.clear_active_resume(db)

    assert service.get_active_resume_id(db) is None

    # Clearing again must remain safe.

    service.clear_active_resume(db)

    assert service.get_active_resume_id(db) is None

    # Resume document is not deleted.

    assert db.get(ResumeDocument, 1) is not None


# ==================================================
# 8. DELETE ACTIVE RESUME
# ==================================================


def test_delete_active_resume(db):

    service.set_active_resume(db, 1)

    resume = db.get(ResumeDocument, 1)

    db.delete(resume)

    db.commit()

    assert service.get_active_resume_id(db) is None

    assert db.get(ResumeDocument, 2) is not None


# ==================================================
# 9. DATABASE SINGLETON CONSTRAINT
# ==================================================


def test_singleton_constraint(db):

    db.add(
        ActiveResumeSelection(
            id=2,
            resume_id=1,
        )
    )

    with pytest.raises(IntegrityError):

        db.commit()

    db.rollback()


# ==================================================
# 10. SELECTION PERSISTS ACROSS SESSIONS
# ==================================================


def test_selection_persists(db):

    service.set_active_resume(db, 2)

    with Session(db.get_bind()) as another_session:

        assert (
            service.get_active_resume_id(
                another_session
            ) == 2
        )


# ==================================================
# 11. REUSE PROFILE READINESS SERVICE
# ==================================================


def test_active_resume_readiness(
    db,
    monkeypatch,
):

    service.set_active_resume(db, 1)

    readiness = ProfileReadiness(
        profile_type="resume",
        source_id=1,
        status="verified",
        profile_id=10,
    )

    loader = Mock(
        return_value=readiness,
    )

    monkeypatch.setattr(
        service,
        "get_resume_readiness",
        loader,
    )

    result = service.get_active_resume_readiness(db)

    assert result == readiness

    assert not result.automatic_matching_allowed

    loader.assert_called_once_with(db, 1)