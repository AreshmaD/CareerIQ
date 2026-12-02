from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query
)

from sqlalchemy.orm import Session

from app.database import get_db

from app.models import (
    ApplicationStatus,
    Priority
)

from app.schemas.application import (
    ApplicationResponse,
    ApplicationEventResponse,
    ApplicationCreate
)

from app.repositories import application_repository
from app.services import application_service

from app.services.catalog_service import (
    DuplicateRecordError,
    RecordNotFoundError
)

router = APIRouter(
    prefix="/applications",
    tags=["Applications"]
)


@router.get(
    "/",
    response_model=list[ApplicationResponse]
)
def list_applications(
    status: ApplicationStatus | None = None,
    priority: Priority | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: Session = Depends(get_db)
):

    return application_repository.get_applications(
        db=db,
        status=status,
        priority=priority,
        skip=skip,
        limit=limit
    )


@router.get(
    "/{application_id}",
    response_model=ApplicationResponse
)
def get_application(
    application_id: int,
    db: Session = Depends(get_db)
):

    application = (
        application_repository.get_application_by_id(
            db, application_id
        )
    )

    if application is None:
        raise HTTPException(
            status_code=404,
            detail="Application not found"
        )

    return application


@router.get(
    "/{application_id}/events",
    response_model=list[ApplicationEventResponse]
)
def get_application_history(
    application_id: int,
    db: Session = Depends(get_db)
):

    application = (
        application_repository.get_application_by_id(
            db, application_id
        )
    )

    if application is None:
        raise HTTPException(
            status_code=404,
            detail="Application not found"
        )

    return application_repository.get_application_events(
        db, application_id
    )

@router.post(
    "/",
    response_model=ApplicationResponse,
    status_code=201,
    responses={
        404: {"description": "Job not found"},
        409: {"description": "Application already exists"},
        422: {"description": "Invalid application data"}
    }
)
def create_application(
    payload: ApplicationCreate,
    db: Session = Depends(get_db)
):

    try:
        return application_service.create_application(
            db, payload
        )

    except RecordNotFoundError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc)
        ) from exc

    except DuplicateRecordError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc)
        ) from exc

    except application_service.InvalidApplicationError as exc:

        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc