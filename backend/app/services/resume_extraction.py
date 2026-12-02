from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ResumeDocument,
    ResumeExtraction,
    utc_now,
)

from app.services.resume_storage import (
    ResumeNotFoundError,
    read_resume_file,
)

from app.services.text_preprocessing import (
    prepare_document,
)


EXTRACTION_PIPELINE_VERSION = "1.0"


def get_resume_extraction(
    db: Session,
    resume_id: int,
) -> ResumeExtraction | None:

    statement = select(
        ResumeExtraction
    ).where(
        ResumeExtraction.resume_id == resume_id
    )

    return db.scalar(statement)


def extract_and_save_resume(
    db: Session,
    resume_id: int,
    storage_dir: Path,
    force: bool = False,
) -> ResumeExtraction:
    """
    Extract and persist resume text.

    Reuse an existing extraction when its
    source hash and pipeline version match.

    This service owns the transaction.
    Use a dedicated database session.
    """

    try:
        document = db.get(
            ResumeDocument,
            resume_id,
        )

        if document is None:
            raise ResumeNotFoundError(
                "Resume not found."
            )

        existing = get_resume_extraction(
            db,
            resume_id,
        )

        if (
            existing is not None
            and not force
            and existing.source_sha256
            == document.sha256
            and existing.pipeline_version
            == EXTRACTION_PIPELINE_VERSION
        ):
            return existing

        # Read and verify the original document.

        content = read_resume_file(
            document,
            storage_dir,
        )

        # Extract, normalize and assess quality.

        prepared = prepare_document(
            content=content,
            extension=document.extension,
        )

        extraction = prepared.extraction
        quality = prepared.quality

        values = {
            "resume_id": document.id,
            "source_sha256": document.sha256,
            "pipeline_version": (
                EXTRACTION_PIPELINE_VERSION
            ),
            "raw_text": extraction.text,
            "normalized_text": (
                prepared.normalized_text
            ),
            "source_format": (
                extraction.source_format
            ),
            "extraction_method": (
                extraction.extraction_method
            ),
            "page_count": extraction.page_count,
            "pages_with_text": (
                extraction.pages_with_text
            ),
            "raw_character_count": (
                extraction.character_count
            ),
            "character_count": (
                quality.character_count
            ),
            "word_count": quality.word_count,
            "alphanumeric_ratio": (
                quality.alphanumeric_ratio
            ),
            "quality_status": quality.status,
            "quality_warnings": list(
                quality.warnings
            ),
            "extracted_at": utc_now(),
        }

        if existing is None:
            record = ResumeExtraction(
                **values
            )

            db.add(record)

        else:
            # Replace the current extraction.
            # Do not create duplicate records.

            record = existing

            for field, value in values.items():
                setattr(record, field, value)

        db.commit()

    except Exception:
        db.rollback()
        raise

    db.refresh(record)

    return record