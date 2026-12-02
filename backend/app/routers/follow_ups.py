from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query
)

from sqlalchemy.orm import Session

from app.database import get_db

from app.schemas.follow_up import (
    FollowUpCreate,
    FollowUpUpdate,
    FollowUpResponse
)

from app.repositories import follow_up_repository

from app.services import follow_up_service

from app.services.catalog_service import (
    RecordNotFoundError
)


router = APIRouter(
    prefix="/follow-ups",
    tags=["Follow-ups"]
)


@router.get(
    "/",
    response_model=list[FollowUpResponse]
)
def list_follow_ups(
    application_id: int | None = Query(
        default=None, gt=0
    ),
    completed: bool | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: Session = Depends(get_db)
):

    return follow_up_repository.get_follow_ups(
        db=db,
        application_id=application_id,
        completed=completed,
        skip=skip,
        limit=limit
    )


@router.get(
    "/{follow_up_id}",
    response_model=FollowUpResponse,
    responses={
        404: {"description": "Follow-up not found"}
    }
)
def get_follow_up(
    follow_up_id: int,
    db: Session = Depends(get_db)
):

    follow_up = (
        follow_up_repository.get_follow_up_by_id(
            db, follow_up_id
        )
    )

    if follow_up is None:

        raise HTTPException(
            status_code=404,
            detail="Follow-up not found"
        )

    return follow_up


@router.post(
    "/",
    response_model=FollowUpResponse,
    status_code=201,
    responses={
        404: {"description": "Application not found"}
    }
)
def create_follow_up(
    payload: FollowUpCreate,
    db: Session = Depends(get_db)
):

    try:

        return follow_up_service.create_follow_up(
            db, payload
        )

    except RecordNotFoundError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc)
        ) from exc


@router.patch(
    "/{follow_up_id}",
    response_model=FollowUpResponse,
    responses={
        404: {"description": "Follow-up not found"}
    }
)
def update_follow_up(
    follow_up_id: int,
    payload: FollowUpUpdate,
    db: Session = Depends(get_db)
):

    try:

        return follow_up_service.update_follow_up(
            db,
            follow_up_id,
            payload
        )

    except RecordNotFoundError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc)
        ) from exc