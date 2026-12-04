from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
)

from sqlalchemy.orm import Session

from app.database import get_db

from app.profile_management_schemas import (
    ActiveResumeUpdate,
    ActiveResumeResponse,
    ProfileReadinessResponse,
    MatchingReadinessResponse,
)

from app.services.active_resume import (
    ActiveResumeStateError,
    get_active_resume_id,
    set_active_resume,
    clear_active_resume,
)

from app.services.profile_readiness import (
    get_resume_readiness,
    get_job_readiness,
)

from app.services.matching_readiness import (
    get_matching_readiness,
)

from app.routers.profile_reviews import (
    router as profile_reviews_router,
)

router = APIRouter(
    prefix="/profiles",
    tags=["Profile Management"],
)


# ==================================================
# 1. GET ACTIVE RESUME
# ==================================================


@router.get(
    "/active-resume",
    response_model=ActiveResumeResponse,
)
def read_active_resume(
    db: Session = Depends(get_db),
):

    return ActiveResumeResponse(
        resume_id=get_active_resume_id(db),
    )


# ==================================================
# 2. SELECT OR SWITCH ACTIVE RESUME
# ==================================================


@router.put(
    "/active-resume",
    response_model=ActiveResumeResponse,
)
def update_active_resume(
    payload: ActiveResumeUpdate,
    db: Session = Depends(get_db),
):

    try:

        resume_id = set_active_resume(
            db,
            payload.resume_id,
        )

    except ActiveResumeStateError as error:

        if error.code == "resume_not_found":

            raise HTTPException(
                status_code=404,
                detail={
                    "code": error.code,
                    "message": str(error),
                },
            ) from error

        raise

    return ActiveResumeResponse(
        resume_id=resume_id,
    )


# ==================================================
# 3. CLEAR ACTIVE RESUME
# ==================================================


@router.delete(
    "/active-resume",
    response_model=ActiveResumeResponse,
)
def delete_active_resume(
    db: Session = Depends(get_db),
):

    clear_active_resume(db)

    return ActiveResumeResponse(
        resume_id=None,
    )


# ==================================================
# 4. RESUME PROFILE READINESS
# ==================================================


@router.get(
    "/resumes/{resume_id}/readiness",
    response_model=ProfileReadinessResponse,
)
def read_resume_readiness(
    resume_id: int = Path(gt=0),
    db: Session = Depends(get_db),
):

    readiness = get_resume_readiness(
        db,
        resume_id,
    )

    return ProfileReadinessResponse.model_validate(
        readiness
    )


# ==================================================
# 5. JOB PROFILE READINESS
# ==================================================


@router.get(
    "/jobs/{job_id}/readiness",
    response_model=ProfileReadinessResponse,
)
def read_job_readiness(
    job_id: int = Path(gt=0),
    db: Session = Depends(get_db),
):

    readiness = get_job_readiness(
        db,
        job_id,
    )

    return ProfileReadinessResponse.model_validate(
        readiness
    )

@router.get(
    "/jobs/{job_id}/matching-readiness",
    response_model=MatchingReadinessResponse,
)
def read_matching_readiness(
    job_id: int = Path(gt=0),
    db: Session = Depends(get_db),
):

    readiness = get_matching_readiness(
        db,
        job_id,
    )

    return MatchingReadinessResponse.model_validate(
        readiness
    )

router.include_router(profile_reviews_router)
