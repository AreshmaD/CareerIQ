from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
)

from sqlalchemy.orm import Session

from app.database import get_db

from app.ai.embedding_client import EmbeddingError

from app.services.profile_matching import (
    MatchingStateError,
    get_matching_status,
    get_saved_match,
    match_job,
)


router = APIRouter(
    prefix="/jobs",
    tags=["Compatibility Matching"],
)


class MatchingRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    expected_cache_key: str = Field(
        pattern=r"^[a-f0-9]{64}$",
    )

    allow_provisional: StrictBool = False


def matching_http_error(
    error: MatchingStateError,
):

    status_code = (
        404
        if error.code in {
            "resume_not_found",
            "job_not_found",
            "profile_not_found",
        }
        else 409
    )

    return HTTPException(
        status_code=status_code,
        detail={
            "code": error.code,
            "message": error.message,
        },
    )


@router.get("/{job_id}/matching/status")
def read_matching_status(
    job_id: int = Path(gt=0),
    db: Session = Depends(get_db),
):

    return get_matching_status(
        db,
        job_id,
    )


@router.post("/{job_id}/match")
def calculate_job_match(
    request: MatchingRequest,
    job_id: int = Path(gt=0),
    db: Session = Depends(get_db),
):

    try:

        return match_job(
            db=db,
            job_id=job_id,
            allow_provisional=(
                request.allow_provisional
            ),
            expected_cache_key=(
                request.expected_cache_key
            ),
        )

    except MatchingStateError as exc:

        raise matching_http_error(exc) from exc

    except EmbeddingError as exc:

        raise HTTPException(
            status_code=503,
            detail={
                "code": "embedding_unavailable",
                "message": (
                    "Local embedding generation failed. "
                    "Check the Ollama service."
                ),
            },
        ) from exc


@router.get("/{job_id}/match")
def read_saved_match(
    job_id: int = Path(gt=0),
    allow_provisional: bool = False,
    db: Session = Depends(get_db),
):

    try:

        result = get_saved_match(
            db,
            job_id,
            allow_provisional=allow_provisional,
        )

    except MatchingStateError as exc:

        raise matching_http_error(exc) from exc

    if result is None:

        raise HTTPException(
            status_code=404,
            detail={
                "code": "matching_result_not_found",
                "message": (
                    "No current matching report exists."
                ),
            },
        )

    return result