from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query
)

from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.job import JobResponse, JobCreate
from app.services import catalog_service
from app.repositories import job_repository
from app.routers.job_profiles import (
    router as job_profiles_router,
)

router = APIRouter(
    prefix="/jobs",
    tags=["Jobs"]
)


@router.get("/", response_model=list[JobResponse])
def list_jobs(
    search: str | None = None,
    category: str | None = None,
    work_type: str | None = None,
    is_active: bool | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: Session = Depends(get_db)
):

    return job_repository.get_jobs(
        db=db,
        search=search,
        category=category,
        work_type=work_type,
        is_active=is_active,
        skip=skip,
        limit=limit
    )


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: int,
    db: Session = Depends(get_db)
):

    job = job_repository.get_job_by_id(
        db, job_id
    )

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    return job

@router.post(
    "/",
    response_model=JobResponse,
    status_code=201
)
def create_job(
    payload: JobCreate,
    db: Session = Depends(get_db)
):

    try:
        return catalog_service.create_job(
            db, payload
        )

    except catalog_service.RecordNotFoundError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc)
        ) from exc

    except catalog_service.DuplicateRecordError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc)
        ) from exc

router.include_router(job_profiles_router)