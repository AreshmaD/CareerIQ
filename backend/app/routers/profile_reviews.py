from typing import Literal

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

from app.services.profile_review import (
    ReviewStateError,
    acknowledge_review,
    get_review_status,
    get_review_history,
)


router = APIRouter(
    tags=["Human Profile Review"],
)


ResourceType = Literal["resumes", "jobs"]


class ReviewAcknowledgementRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    profile_fingerprint: str = Field(
        pattern=r"^[a-f0-9]{64}$",
    )

    acknowledged: StrictBool

    notes: str | None = Field(
        default=None,
        max_length=1000,
    )


def resolve_profile_type(
    resource_type: ResourceType,
):

    return (
        "resume"
        if resource_type == "resumes"
        else "job"
    )


def review_http_error(
    error: ReviewStateError,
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


@router.get(
    "/{resource_type}/{source_id}/review"
)
def read_profile_review(
    resource_type: ResourceType,
    source_id: int = Path(gt=0),
    db: Session = Depends(get_db),
):

    try:

        return get_review_status(
            db,
            resolve_profile_type(resource_type),
            source_id,
        )

    except ReviewStateError as exc:

        raise review_http_error(exc) from exc


@router.post(
    "/{resource_type}/{source_id}/review"
)
def submit_profile_review(
    resource_type: ResourceType,
    request: ReviewAcknowledgementRequest,
    source_id: int = Path(gt=0),
    db: Session = Depends(get_db),
):

    try:

        return acknowledge_review(
            db=db,
            profile_type=resolve_profile_type(
                resource_type
            ),
            source_id=source_id,
            expected_fingerprint=(
                request.profile_fingerprint
            ),
            acknowledged=request.acknowledged,
            notes=request.notes,
        )

    except ReviewStateError as exc:

        raise review_http_error(exc) from exc


@router.get(
    "/{resource_type}/{source_id}/review/history"
)
def read_profile_review_history(
    resource_type: ResourceType,
    source_id: int = Path(gt=0),
    db: Session = Depends(get_db),
):

    return get_review_history(
        db,
        resolve_profile_type(resource_type),
        source_id,
    )