import logging

from urllib.parse import quote
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
    Query, 
    Response
)
from fastapi import Path as ApiPath

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import ResumeDocument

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

from app.services.resume_storage import (
    ResumeNotFoundError,
    ResumeCleanupError,
    read_resume_file,
    delete_resume,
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

@router.get(
    "/",
    response_model=list[ResumeRead],
)
def list_resumes(
    response: Response,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    statement = (
        select(ResumeDocument)
        .order_by(
            ResumeDocument.created_at.desc(),
            ResumeDocument.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    )

    documents = db.scalars(statement).all()

    response.headers["Cache-Control"] = "no-store"

    return [
        ResumeRead.model_validate(document)
        for document in documents
    ]

def get_resume_or_404(
    db: Session,
    resume_id: int,
) -> ResumeDocument:
    document = db.get(
        ResumeDocument,
        resume_id,
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Resume not found.",
        )

    return document

@router.get(
    "/{resume_id}",
    response_model=ResumeRead,
)
def get_resume(
    response: Response,
    resume_id: int = ApiPath(
        ...,
        ge=1,
        le=2**63 - 1,
    ),
    db: Session = Depends(get_db),
):
    document = get_resume_or_404(
        db,
        resume_id,
    )

    response.headers["Cache-Control"] = "no-store"

    return ResumeRead.model_validate(
        document
    )

@router.get(
    "/{resume_id}/download",
    response_class=Response,
)
def download_resume(
    resume_id: int = ApiPath(
        ...,
        ge=1,
        le=2**63 - 1,
    ),
    db: Session = Depends(get_db),
):
    document = get_resume_or_404(
        db,
        resume_id,
    )

    try:
        storage_dir = resolve_storage_dir(db)

        content = read_resume_file(
            document,
            storage_dir,
        )

    except ResumeStorageError as exc:
        logger.error(
            "Resume download failed: %s",
            type(exc).__name__,
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve stored resume.",
        ) from exc

    encoded_filename = quote(
        document.original_filename,
        safe="",
    )

    fallback_filename = (
        f"resume{document.extension}"
    )

    return Response(
        content=content,
        media_type=document.content_type,
        headers={
            "Content-Disposition": (
                f'attachment; filename="{fallback_filename}"; '
                f"filename*=UTF-8''{encoded_filename}"
            ),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )

@router.delete(
    "/{resume_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def remove_resume(
    resume_id: int = ApiPath(
        ...,
        ge=1,
        le=2**63 - 1,
    ),
    db: Session = Depends(get_db),
):
    document = get_resume_or_404(
        db,
        resume_id,
    )

    try:
        storage_dir = resolve_storage_dir(db)

        delete_resume(
            db,
            document,
            storage_dir,
        )

    except ResumeNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail="Resume not found.",
        ) from exc

    except ResumeCleanupError as exc:
        logger.error(
            "Resume file cleanup failed: resume_id=%s",
            resume_id,
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Resume metadata was deleted, "
                "but physical file cleanup requires attention."
            ),
        ) from exc

    except (
        ResumeStorageError,
        SQLAlchemyError,
        OSError,
    ) as exc:
        logger.error(
            "Resume deletion failed: %s",
            type(exc).__name__,
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to delete resume.",
        ) from exc

    return Response(
        status_code=status.HTTP_204_NO_CONTENT,
    )