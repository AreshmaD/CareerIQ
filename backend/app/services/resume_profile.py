import hashlib
import json

from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ResumeDocument,
    ResumeProfileRecord,
    utc_now,
)

from app.ai.config import OllamaConfig
from app.ai.ollama_client import OllamaClient

from app.ai.resume_schemas import (
    RESUME_SCHEMA_VERSION,
)

from app.ai.prompts.resume_prompt import (
    RESUME_PROMPT_VERSION,
)

from app.ai.resume_verifier import (
    VERIFICATION_VERSION,
    parse_and_verify_resume,
)

from app.services import resume_extraction


class ProfileStateError(ValueError):

    def __init__(
        self,
        code: str,
        message: str,
    ):
        self.code = code
        super().__init__(message)


def load_profile_source(
    db: Session,
    resume_id: int,
):
    document = db.get(
        ResumeDocument,
        resume_id,
    )

    if document is None:
        raise ProfileStateError(
            "resume_not_found",
            "Resume not found.",
        )

    extraction = (
        resume_extraction.get_resume_extraction(
            db,
            resume_id,
        )
    )

    if extraction is None:
        raise ProfileStateError(
            "extraction_required",
            "Extract the resume text before AI parsing.",
        )

    if (
        extraction.source_sha256 != document.sha256
        or extraction.pipeline_version
        != resume_extraction.EXTRACTION_PIPELINE_VERSION
    ):
        raise ProfileStateError(
            "stale_extraction",
            "Refresh the resume text extraction first.",
        )

    return document, extraction

def build_profile_cache_key(
    document,
    extraction,
    config: OllamaConfig,
) -> str:

    payload = {
        "storage_key": document.storage_key,
        "source_sha256": document.sha256,
        "extraction_id": extraction.id,
        "normalized_text": extraction.normalized_text,
        "extraction_version": extraction.pipeline_version,
        "extraction_quality": extraction.quality_status,
        "extraction_warnings": extraction.quality_warnings,
        "model_config": asdict(config),
        "schema_version": RESUME_SCHEMA_VERSION,
        "prompt_version": RESUME_PROMPT_VERSION,
        "verification_version": VERIFICATION_VERSION,
    }

    serialized = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def find_saved_profile(
    db: Session,
    extraction_id: int,
) -> ResumeProfileRecord | None:

    return db.scalar(
        select(ResumeProfileRecord).where(
            ResumeProfileRecord.extraction_id
            == extraction_id
        )
    )

def get_current_resume_profile(
    db: Session,
    resume_id: int,
    config: OllamaConfig | None = None,
) -> ResumeProfileRecord:

    config = config or OllamaConfig()

    document, extraction = load_profile_source(
        db,
        resume_id,
    )

    record = find_saved_profile(
        db,
        extraction.id,
    )

    if record is None:
        raise ProfileStateError(
            "profile_not_found",
            "Resume has not been AI parsed yet.",
        )

    expected_key = build_profile_cache_key(
        document,
        extraction,
        config,
    )

    if record.cache_key != expected_key:
        raise ProfileStateError(
            "stale_profile",
            "Resume profile is outdated. Parse again.",
        )

    return record

def parse_and_save_resume(
    db: Session,
    resume_id: int,
    force: bool = False,
    client: OllamaClient | None = None,
) -> ResumeProfileRecord:

    client = client or OllamaClient()

    config = client.config

    try:
        document, extraction = load_profile_source(
            db,
            resume_id,
        )

        cache_key = build_profile_cache_key(
            document,
            extraction,
            config,
        )

        existing = find_saved_profile(
            db,
            extraction.id,
        )

        if (
            existing is not None
            and not force
            and existing.cache_key == cache_key
        ):
            return existing

        # Capture the input before releasing
        # the database transaction.

        normalized_text = extraction.normalized_text

        extraction_id = extraction.id

        extraction_quality = extraction.quality_status

        # Do not hold a database transaction open
        # during potentially slow LLM inference.
        # This service requires a dedicated session.

        db.rollback()

        result = parse_and_verify_resume(
            normalized_text,
            client=client,
        )

        issues = [
            asdict(issue)
            for issue in result.issues
        ]

        if extraction_quality != "ok":
            issues.append({
                "path": "extraction",
                "code": "extraction_review_required",
                "message": (
                    "Document extraction requires review."
                ),
            })

        profile = result.profile

        has_professional_information = any([
            profile.skills,
            profile.work_experience,
            profile.education,
            profile.projects,
            profile.certifications,
        ])

        if not has_professional_information:
            issues.append({
                "path": "profile",
                "code": "no_professional_information",
                "message": (
                    "No usable professional "
                    "qualifications were retained."
                ),
            })

        status = (
            "review_required"
            if issues
            else "ok"
        )

        # Acquire a short SQLite write transaction.
        # Recheck the source after inference.

        db.connection().exec_driver_sql(
            "BEGIN IMMEDIATE"
        )

        current_document, current_extraction = (
            load_profile_source(
                db,
                resume_id,
            )
        )

        current_key = build_profile_cache_key(
            current_document,
            current_extraction,
            config,
        )

        if (
            current_extraction.id != extraction_id
            or current_key != cache_key
        ):
            raise ProfileStateError(
                "source_changed",
                "Resume extraction changed during parsing. "
                "Please parse again.",
            )

        existing = find_saved_profile(
            db,
            extraction_id,
        )

        # Another request may have completed
        # parsing while this request was running.

        if (
            existing is not None
            and not force
            and existing.cache_key == cache_key
        ):
            db.commit()
            return existing

        values = {
            "extraction_id": extraction_id,
            "cache_key": cache_key,
            "model_name": config.model,
            "schema_version": RESUME_SCHEMA_VERSION,
            "prompt_version": RESUME_PROMPT_VERSION,
            "verification_version": (
                VERIFICATION_VERSION
            ),
            "profile_json": (
                profile.model_dump(mode="json")
            ),
            "verification_json": {
                "checked_items": result.checked_items,
                "retained_items": result.retained_items,
                "excluded_items": result.excluded_items,
                "retention_rate": result.retention_rate,
                "issues": issues,
                "repairs": [
                    asdict(repair)
                    for repair in result.repairs
                ],
            },
            "verification_status": status,
            "eligible_for_matching": (
                status == "ok"
                and result.eligible_for_matching
                and has_professional_information
            ),
            "parsed_at": utc_now(),
        }

        if existing is None:
            record = ResumeProfileRecord(**values)

            db.add(record)

        else:
            record = existing

            for field, value in values.items():
                setattr(record, field, value)

        db.commit()

    except Exception:
        db.rollback()
        raise

    db.refresh(record)

    return record