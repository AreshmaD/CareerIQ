from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Job,
    JobDescriptionProfileRecord,
    utc_now,
)

from app.ai.config import (
    OllamaConfig,
    get_job_description_config,
)

from app.ai.ollama_client import OllamaClient

from app.ai.job_description_pipeline import (
    analyze_job_description,
)

from app.services.job_profile_cache import (
    build_job_profile_cache_identity,
)


JOB_PROFILE_SERVICE_VERSION = "1.0"


# ==================================================
# 1. SERVICE ERRORS
# ==================================================


class JobProfileStateError(ValueError):

    def __init__(
        self,
        code: str,
        message: str,
    ):
        self.code = code
        super().__init__(message)


# ==================================================
# 2. LOAD THE ORIGINAL JOB DESCRIPTION
# ==================================================


def load_job_profile_source(
    db: Session,
    job_id: int,
) -> Job:

    job = db.scalar(
        select(Job)
        .where(Job.id == job_id)
        .execution_options(
            populate_existing=True
        )
    )

    if job is None:

        raise JobProfileStateError(
            "job_not_found",
            "Job not found.",
        )

    if (
        not job.description
        or not job.description.strip()
    ):

        raise JobProfileStateError(
            "job_description_required",
            "Job description is required "
            "before AI analysis.",
        )

    return job


# ==================================================
# 3. FIND AN EXISTING PROFILE
# ==================================================


def find_saved_job_profile(
    db: Session,
    job_id: int,
) -> JobDescriptionProfileRecord | None:

    return db.scalar(
        select(JobDescriptionProfileRecord)
        .where(
            JobDescriptionProfileRecord.job_id
            == job_id
        )
        .execution_options(
            populate_existing=True
        )
    )


# ==================================================
# 4. RETURN A CURRENT SAVED PROFILE
# ==================================================


def get_current_job_profile(
    db: Session,
    job_id: int,
    config: OllamaConfig | None = None,
) -> JobDescriptionProfileRecord:

    config = (
        config
        or get_job_description_config()
    )

    job = load_job_profile_source(
        db,
        job_id,
    )

    record = find_saved_job_profile(
        db,
        job_id,
    )

    if record is None:

        raise JobProfileStateError(
            "profile_not_found",
            "Job description has not been "
            "AI analyzed yet.",
        )

    identity = build_job_profile_cache_identity(
        job_id=job_id,
        description=job.description,
        config=config,
        source_format="text",
    )

    if (
        record.cache_key != identity.cache_key
        or record.source_hash != identity.source_hash
    ):

        raise JobProfileStateError(
            "stale_profile",
            "The saved job profile is outdated. "
            "Analyze the job description again.",
        )

    return record


# ==================================================
# 5. BUILD VERIFICATION REPORT
# ==================================================


def build_verification_report(
    result,
) -> dict:

    verification = result.verification

    return {
        "pipeline_version": (
            result.pipeline_version
        ),

        "document_quality": (
            result.prepared.quality.status
        ),

        "document_quality_warnings": list(
            result.prepared.quality.warnings
        ),

        "section_count": len(
            result.prepared.sections
        ),

        "checked_items": (
            verification.checked_items
        ),

        "retained_items": (
            verification.retained_items
        ),

        "excluded_items": (
            verification.excluded_items
        ),

        "retention_rate": (
            verification.retention_rate
        ),

        "qualification_count": (
            verification.qualification_count
        ),

        "status": verification.status,

        "passes_verification_gate": (
            verification.passes_verification_gate
        ),

        "matching_enabled": False,

        "eligible_for_matching": False,

        "repair_count": len(
            verification.repairs
        ),

        "repairs": [
            asdict(repair)
            for repair in verification.repairs
        ],

        "issues": [
            asdict(issue)
            for issue in verification.issues
        ],
    }


# ==================================================
# 6. ANALYZE AND SAVE A JOB PROFILE
# ==================================================


def _analyze_and_save_job_profile_unlocked(
    db: Session,
    job_id: int,
    force: bool = False,
    client: OllamaClient | None = None,
) -> JobDescriptionProfileRecord:

    # This service must own its database transaction.
    # Do not pass a session with unrelated pending work.

    if db.new or db.dirty or db.deleted:

        raise JobProfileStateError(
            "pending_session_changes",
            "Job profile analysis requires "
            "a dedicated database session.",
        )

    if client is None:

        client = OllamaClient(
            config=get_job_description_config()
        )

    config = client.config

    try:

        # ------------------------------------------
        # A. Load and snapshot the current source
        # ------------------------------------------

        job = load_job_profile_source(
            db,
            job_id,
        )

        description = job.description

        identity = (
            build_job_profile_cache_identity(
                job_id=job_id,
                description=description,
                config=config,
                source_format="text",
            )
        )

        existing = find_saved_job_profile(
            db,
            job_id,
        )

        # ------------------------------------------
        # B. Reuse an existing current profile
        # ------------------------------------------

        if (
            existing is not None
            and not force
            and existing.cache_key == identity.cache_key
            and existing.source_hash == identity.source_hash
        ):

            return existing

        # ------------------------------------------
        # C. Release transaction before AI inference
        # ------------------------------------------

        db.rollback()

        # ------------------------------------------
        # D. Execute the complete AI pipeline
        # ------------------------------------------

        result = analyze_job_description(
            description,
            source_format="text",
            client=client,
        )

        verification = result.verification

        report = build_verification_report(
            result
        )

        # ------------------------------------------
        # E. Acquire a short SQLite write transaction
        # ------------------------------------------

        db.connection().exec_driver_sql(
            "BEGIN IMMEDIATE"
        )

        # ------------------------------------------
        # F. Recheck source after AI inference
        # ------------------------------------------

        try:

            current_job = load_job_profile_source(
                db,
                job_id,
            )

        except JobProfileStateError as error:

            raise JobProfileStateError(
                "source_changed",
                "The job description was removed "
                "or changed during analysis.",
            ) from error

        current_identity = (
            build_job_profile_cache_identity(
                job_id=job_id,
                description=current_job.description,
                config=config,
                source_format="text",
            )
        )

        if (
            current_identity.cache_key
            != identity.cache_key
        ):

            raise JobProfileStateError(
                "source_changed",
                "The job description changed "
                "during AI analysis. Please try again.",
            )

        # ------------------------------------------
        # G. Check whether another request saved it
        # ------------------------------------------

        existing = find_saved_job_profile(
            db,
            job_id,
        )

        if (
            existing is not None
            and not force
            and existing.cache_key == identity.cache_key
            and existing.source_hash == identity.source_hash
        ):

            db.commit()

            return existing

        # ------------------------------------------
        # H. Build the database record
        # ------------------------------------------

        values = {
            "job_id": job_id,

            "source_hash": identity.source_hash,

            "cache_key": identity.cache_key,

            "model_name": config.model,

            "pipeline_versions": (
                identity.pipeline_versions
            ),

            "profile_json": (
                result.verified_profile.model_dump(
                    mode="json"
                )
            ),

            "verification_json": report,

            "verification_status": (
                verification.status
            ),

            "passes_verification_gate": (
                verification.passes_verification_gate
            ),

            # Automatic matching remains disabled.
            "eligible_for_matching": False,

            "parsed_at": utc_now(),
        }

        # ------------------------------------------
        # I. Insert or update the profile
        # ------------------------------------------

        if existing is None:

            record = JobDescriptionProfileRecord(
                **values
            )

            db.add(record)

        else:

            record = existing

            for field, value in values.items():

                setattr(
                    record,
                    field,
                    value,
                )

        db.commit()

    except Exception:

        db.rollback()

        raise

    db.refresh(record)

    return record

def analyze_and_save_job_profile(
    db: Session,
    job_id: int,
    force: bool = False,
    client: OllamaClient | None = None,
) -> JobDescriptionProfileRecord:

    from app.services.job_profile_locks import (
        job_profile_lock,
    )

    # Reject sessions containing unrelated
    # pending database changes.

    if db.new or db.dirty or db.deleted:

        raise JobProfileStateError(
            "pending_session_changes",
            "Job profile analysis requires "
            "a dedicated database session.",
        )

    engine = db.get_bind(
        mapper=Job
    ).engine

    # Release any existing read transaction
    # before waiting for the job-specific lock.
    #
    # This service requires a dedicated session.

    db.rollback()

    with job_profile_lock(engine, job_id):

        # The existing service checks the cache again
        # after this request acquires the lock.

        return _analyze_and_save_job_profile_unlocked(
            db=db,
            job_id=job_id,
            force=force,
            client=client,
        )