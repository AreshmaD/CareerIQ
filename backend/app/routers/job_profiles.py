from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from sqlalchemy.orm import Session

from app.database import get_db

from app.ai.ollama_client import OllamaError

from app.ai.job_description_parser import (
    JobDescriptionParsingError,
)

from app.services.job_description_preprocessing import (
    JobDescriptionPreprocessingError,
)

from app.job_profile_schemas import (
    JobProfileResponse,
)

from app.services.job_profile import (
    JobProfileStateError,
    analyze_and_save_job_profile,
    get_current_job_profile,
)


router = APIRouter(
    tags=["Job Description Intelligence"],
)


# ==================================================
# 1. STRUCTURED ERROR RESPONSE
# ==================================================


def api_error(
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
    )


# ==================================================
# 2. JOB PROFILE STATE ERRORS
# ==================================================


def map_profile_state_error(
    error: JobProfileStateError,
) -> HTTPException:

    status_codes = {
        "job_not_found": 404,
        "profile_not_found": 404,
        "stale_profile": 409,
        "source_changed": 409,
        "job_description_required": 422,
        "pending_session_changes": 500,
    }

    status_code = status_codes.get(
        error.code,
        500,
    )

    message = (
        str(error)
        if status_code < 500
        else "Job profile operation could not be completed."
    )

    return api_error(
        status_code=status_code,
        code=error.code,
        message=message,
    )


# ==================================================
# 3. AI SERVICE ERRORS
# ==================================================


def map_ollama_error(
    error: OllamaError,
) -> HTTPException:

    if error.code == "ollama_timeout":

        return api_error(
            status_code=504,
            code=error.code,
            message=(
                "The local AI model took too long "
                "to respond. Please try again."
            ),
        )

    if error.code in {
        "invalid_structured_output",
        "incomplete_response",
        "invalid_response",
        "empty_response",
        "invalid_response_envelope",
    }:

        return api_error(
            status_code=502,
            code=error.code,
            message=(
                "The AI model did not return "
                "a valid complete job profile."
            ),
        )

    return api_error(
        status_code=503,
        code=error.code,
        message=(
            "The local AI service is unavailable "
            "or could not complete the request."
        ),
    )


# ==================================================
# 4. ANALYZE AND SAVE JOB DESCRIPTION
# ==================================================


@router.post(
    "/{job_id}/analyze",
    response_model=JobProfileResponse,
)
def analyze_job(
    job_id: int,
    force: bool = Query(
        default=False,
        description=(
            "Ignore the existing cache and "
            "perform a fresh AI analysis."
        ),
    ),
    db: Session = Depends(get_db),
) -> JobProfileResponse:

    try:

        record = analyze_and_save_job_profile(
            db=db,
            job_id=job_id,
            force=force,
        )

        return JobProfileResponse.model_validate(
            record
        )

    except JobProfileStateError as error:

        raise map_profile_state_error(
            error
        ) from error

    except JobDescriptionPreprocessingError as error:

        raise api_error(
            status_code=422,
            code=error.code,
            message=str(error),
        ) from error

    except JobDescriptionParsingError as error:

        if error.code == "empty_extracted_profile":

            raise api_error(
                status_code=502,
                code=error.code,
                message=(
                    "The AI model returned "
                    "an empty job profile."
                ),
            ) from error

        raise api_error(
            status_code=422,
            code=error.code,
            message=str(error),
        ) from error

    except OllamaError as error:

        raise map_ollama_error(
            error
        ) from error


# ==================================================
# 5. RETRIEVE CURRENT JOB PROFILE
# ==================================================


@router.get(
    "/{job_id}/profile",
    response_model=JobProfileResponse,
)
def read_job_profile(
    job_id: int,
    db: Session = Depends(get_db),
) -> JobProfileResponse:

    try:

        record = get_current_job_profile(
            db=db,
            job_id=job_id,
        )

        return JobProfileResponse.model_validate(
            record
        )

    except JobProfileStateError as error:

        raise map_profile_state_error(
            error
        ) from error