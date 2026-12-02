import logging

from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.resume_schemas import ResumeRead

from app.services.resume_files import (
    MAX_FILE_SIZE,
    ResumeValidationError,
    validate_resume_upload,
)

from app.services.resume_storage import (
    DuplicateResumeError,
    ResumeStorageError,
    get_resume_storage_dir,
    store_resume,
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/resumes",
    tags=["Resumes"],
)


def resolve_storage_dir(db: Session) -> Path:
    bind = db.get_bind()

    engine = getattr(bind, "engine", bind)

    database_path = engine.url.database

    if (
        not database_path
        or database_path == ":memory:"
    ):
        raise ResumeStorageError(
            "File-based database is required."
        )

    return get_resume_storage_dir(
        Path(database_path).resolve()
    )


@router.post(
    "/",
    response_model=ResumeRead,
    status_code=status.HTTP_201_CREATED,
)
def upload_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    # Check the uploaded document's size.

    file_size = file.size

    if file_size is None:
        file_size = file.file.seek(0, 2)

    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 10 MB limit.",
        )

    try:
        file.file.seek(0)

        validated = validate_resume_upload(
            filename=file.filename or "",
            stream=file.file,
        )

        storage_dir = resolve_storage_dir(db)

        document = store_resume(
            db=db,
            validated=validated,
            storage_dir=storage_dir,
        )

        return ResumeRead.model_validate(
            document
        )

    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except DuplicateResumeError as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "message": str(exc),
                "existing_resume_id": exc.existing_id,
            },
        ) from exc

    except (
        ResumeStorageError,
        SQLAlchemyError,
        OSError,
    ) as exc:
        logger.error(
            "Resume upload failed: %s",
            type(exc).__name__,
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to store resume.",
        ) from exc