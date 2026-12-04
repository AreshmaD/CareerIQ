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

from app.resume_schemas import ResumeExtractionRead, ResumeProfileRead

from app.ai.ollama_client import OllamaError

from app.ai.resume_parser import ResumeParsingError

from app.services.resume_profile import (
    ProfileStateError,
    parse_and_save_resume,
    get_current_resume_profile,
)

from app.services.document_extraction import (
    DocumentExtractionError,
)

from app.services.resume_extraction import (
    extract_and_save_resume,
    get_resume_extraction,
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

def extraction_http_error(
    status_code: int,
    code: str,
    message: str,
) -> HTTPException:

    return HTTPException(
        status_code=status_code,
        detail={
            "code": code,
            "message": message,
        },
        headers={
            "Cache-Control": "no-store",
        },
    )

@router.post(
    "/{resume_id}/extract",
    response_model=ResumeExtractionRead,
)
def extract_resume(
    response: Response,
    resume_id: int = ApiPath(
        ...,
        ge=1,
        le=2**63 - 1,
    ),
    force: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    try:
        storage_dir = resolve_storage_dir(db)

        result = extract_and_save_resume(
            db=db,
            resume_id=resume_id,
            storage_dir=storage_dir,
            force=force,
        )

    except ResumeNotFoundError as exc:
        raise extraction_http_error(
            404,
            "resume_not_found",
            "Resume not found.",
        ) from exc

    except DocumentExtractionError as exc:
        raise extraction_http_error(
            422,
            exc.code,
            str(exc),
        ) from exc

    except (
        ResumeStorageError,
        SQLAlchemyError,
        OSError,
    ) as exc:

        logger.error(
            "Resume extraction failed: %s",
            type(exc).__name__,
        )

        raise extraction_http_error(
            500,
            "extraction_failed",
            "Unable to process the stored resume.",
        ) from exc

    response.headers["Cache-Control"] = "no-store"

    return ResumeExtractionRead.model_validate(
        result
    )

@router.get(
    "/{resume_id}/extraction",
    response_model=ResumeExtractionRead,
)
def retrieve_resume_extraction(
    response: Response,
    resume_id: int = ApiPath(
        ...,
        ge=1,
        le=2**63 - 1,
    ),
    db: Session = Depends(get_db),
):
    try:
        document = db.get(
            ResumeDocument,
            resume_id,
        )

        if document is None:
            raise extraction_http_error(
                404,
                "resume_not_found",
                "Resume not found.",
            )

        result = get_resume_extraction(
            db,
            resume_id,
        )

        if result is None:
            raise extraction_http_error(
                404,
                "extraction_not_found",
                "Resume has not been extracted yet.",
            )

    except SQLAlchemyError as exc:
        logger.error(
            "Extraction retrieval failed: %s",
            type(exc).__name__,
        )

        raise extraction_http_error(
            500,
            "extraction_retrieval_failed",
            "Unable to retrieve resume extraction.",
        ) from exc

    response.headers["Cache-Control"] = "no-store"

    return ResumeExtractionRead.model_validate(
        result
    )

def profile_state_http_error(
    exc: ProfileStateError,
) -> HTTPException:

    status_code = (
        404
        if exc.code in (
            "resume_not_found",
            "profile_not_found",
        )
        else 409
    )

    return extraction_http_error(
        status_code,
        exc.code,
        str(exc),
    )


def ollama_http_error(
    exc: OllamaError,
) -> HTTPException:

    if exc.code == "ollama_timeout":
        status_code = 504

    elif exc.code in (
        "ollama_unavailable",
        "model_not_found",
    ):
        status_code = 503

    else:
        status_code = 502

    return extraction_http_error(
        status_code,
        exc.code,
        str(exc),
    )

@router.post(
    "/{resume_id}/parse",
    response_model=ResumeProfileRead,
)
def parse_resume_profile(
    response: Response,
    resume_id: int = ApiPath(
        ...,
        ge=1,
        le=2**63 - 1,
    ),
    force: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    try:
        record = parse_and_save_resume(
            db=db,
            resume_id=resume_id,
            force=force,
        )

        result = ResumeProfileRead.model_validate(
            record
        )

    except ProfileStateError as exc:
        raise profile_state_http_error(exc) from exc

    except ResumeParsingError as exc:
        raise extraction_http_error(
            422,
            exc.code,
            str(exc),
        ) from exc

    except OllamaError as exc:
        raise ollama_http_error(exc) from exc

    except (SQLAlchemyError, ValueError) as exc:

        logger.error(
            "Resume profile persistence failed: %s",
            type(exc).__name__,
        )

        raise extraction_http_error(
            500,
            "profile_processing_failed",
            "Unable to process the resume profile.",
        ) from exc

    response.headers["Cache-Control"] = "no-store"

    return result

@router.get(
    "/{resume_id}/profile",
    response_model=ResumeProfileRead,
)
def retrieve_resume_profile(
    response: Response,
    resume_id: int = ApiPath(
        ...,
        ge=1,
        le=2**63 - 1,
    ),
    db: Session = Depends(get_db),
):
    try:
        record = get_current_resume_profile(
            db,
            resume_id,
        )

        result = ResumeProfileRead.model_validate(
            record
        )

    except ProfileStateError as exc:
        raise profile_state_http_error(exc) from exc

    except (SQLAlchemyError, ValueError) as exc:

        logger.error(
            "Resume profile retrieval failed: %s",
            type(exc).__name__,
        )

        raise extraction_http_error(
            500,
            "profile_retrieval_failed",
            "Unable to retrieve the resume profile.",
        ) from exc

    response.headers["Cache-Control"] = "no-store"

    return result

