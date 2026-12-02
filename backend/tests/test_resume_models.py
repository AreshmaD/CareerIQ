from datetime import timezone

import pytest

from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import ResumeDocument
from app.resume_schemas import ResumeCreate, ResumeRead
from app.services.resume_files import MAX_FILE_SIZE


@pytest.fixture
def resume_db():
    engine = create_engine(
        "sqlite:///:memory:"
    )

    ResumeDocument.__table__.create(engine)

    try:
        with Session(engine) as session:
            yield session
    finally:
        engine.dispose()


@pytest.fixture
def resume_metadata():
    return {
        "original_filename": "resume.pdf",
        "storage_key": "a" * 32 + ".pdf",
        "extension": ".pdf",
        "content_type": "application/pdf",
        "size_bytes": 2048,
        "sha256": "b" * 64,
    }


def test_create_resume_document(
    resume_db,
    resume_metadata,
):
    payload = ResumeCreate(**resume_metadata)

    document = ResumeDocument(
        **payload.model_dump()
    )

    resume_db.add(document)
    resume_db.commit()
    resume_db.refresh(document)

    assert document.id is not None
    assert document.original_filename == "resume.pdf"
    assert document.size_bytes == 2048
    assert document.sha256 == "b" * 64
    assert document.created_at is not None


def test_duplicate_sha256_is_rejected(
    resume_db,
    resume_metadata,
):
    first = ResumeDocument(**resume_metadata)

    resume_db.add(first)
    resume_db.commit()

    second_metadata = {
        **resume_metadata,
        "original_filename": "resume_copy.pdf",
        "storage_key": "c" * 32 + ".pdf",
    }

    second = ResumeDocument(**second_metadata)

    resume_db.add(second)

    with pytest.raises(IntegrityError):
        resume_db.commit()

    resume_db.rollback()


def test_duplicate_storage_key_is_rejected(
    resume_db,
    resume_metadata,
):
    first = ResumeDocument(**resume_metadata)

    resume_db.add(first)
    resume_db.commit()

    second_metadata = {
        **resume_metadata,
        "sha256": "c" * 64,
    }

    resume_db.add(
        ResumeDocument(**second_metadata)
    )

    with pytest.raises(IntegrityError):
        resume_db.commit()

    resume_db.rollback()


@pytest.mark.parametrize(
    "size",
    [0, MAX_FILE_SIZE + 1],
)
def test_database_rejects_invalid_file_size(
    resume_db,
    resume_metadata,
    size,
):
    metadata = {
        **resume_metadata,
        "size_bytes": size,
    }

    resume_db.add(
        ResumeDocument(**metadata)
    )

    with pytest.raises(IntegrityError):
        resume_db.commit()

    resume_db.rollback()


@pytest.mark.parametrize(
    "changes",
    [
        {"sha256": "invalid"},
        {"storage_key": "../resume.pdf"},
        {"storage_key": "a" * 32 + ".docx"},
        {"content_type": "text/plain"},
        {"size_bytes": MAX_FILE_SIZE + 1},
        {"original_filename": "../resume.pdf"},
    ],
)
def test_schema_rejects_invalid_metadata(
    resume_metadata,
    changes,
):
    metadata = {
        **resume_metadata,
        **changes,
    }

    with pytest.raises(ValidationError):
        ResumeCreate(**metadata)


def test_public_schema_hides_internal_metadata(
    resume_db,
    resume_metadata,
):
    document = ResumeDocument(**resume_metadata)

    resume_db.add(document)
    resume_db.commit()
    resume_db.refresh(document)

    response = ResumeRead.model_validate(
        document
    )

    result = response.model_dump()

    assert result["id"] == document.id

    assert result["original_filename"] == "resume.pdf"

    assert "storage_key" not in result
    assert "sha256" not in result

    assert response.created_at.tzinfo == timezone.utc