import hashlib
import json
import math

from copy import deepcopy
from dataclasses import asdict, dataclass, replace

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.profile_match_models import ProfileMatch

from app.ai.resume_schemas import ResumeProfile

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.ai.embedding_client import (
    EmbeddingClient,
    EMBEDDING_VERSION,
)

from app.ai.skill_normalizer import (
    SKILL_NORMALIZATION_VERSION,
)

from app.ai.skill_matcher import (
    SKILL_MATCHING_VERSION,
    DEFAULT_SEMANTIC_THRESHOLD,
)

from app.ai.qualification_matcher import (
    evaluate_qualifications,
    QUALIFICATION_MATCHING_VERSION,
)

from app.ai.compatibility_scorer import (
    calculate_compatibility,
    COMPATIBILITY_SCORING_VERSION,
    DEFAULT_REQUIRED_WEIGHT,
)

from app.ai.skill_gap_analyzer import (
    analyze_skill_gaps_report,
    SKILL_GAP_ANALYSIS_VERSION,
)

from app.services.active_resume import (
    get_active_resume_id,
)

from app.services.resume_profile import (
    get_current_resume_profile,
    ProfileStateError,
)

from app.services.job_profile import (
    get_current_job_profile,
    JobProfileStateError,
)

from app.services.profile_review import (
    build_profile_fingerprint,
)

from app.services.matching_authorization import (
    authorize_reviewed_profile,
    MatchingAuthorizationError,
    MATCHING_AUTHORIZATION_VERSION,
)


MATCHING_SERVICE_VERSION = "1.1"

EMBEDDING_MODEL_REVISION = "1"


# ================================================
# ERROR AND SNAPSHOT MODELS
# ================================================

class MatchingStateError(Exception):

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


@dataclass(frozen=True)
class MatchingSnapshot:

    resume_id: int
    job_id: int

    resume_fingerprint: str
    job_fingerprint: str

    resume_profile: dict
    job_profile: dict

    review_context: tuple[dict, ...] = ()

    @property
    def analysis_mode(self) -> str:

        return (
            "provisional"
            if self.review_context
            else "verified_only"
        )


# ================================================
# PROFILE AUTHORIZATION
# ================================================

def authorize_profile(
    db,
    profile_type,
    source_id,
    record,
    fingerprint,
    gate_passed,
    allow_provisional,
):

    if (
        record.verification_status == "ok"
        and gate_passed
    ):
        return None

    if (
        not allow_provisional
        or record.verification_status != "review_required"
    ):
        raise MatchingStateError(
            f"{profile_type}_not_verified",
            f"The {profile_type} profile is not verified.",
        )

    try:

        return authorize_reviewed_profile(
            db=db,
            profile_type=profile_type,
            source_id=source_id,
            record=record,
            fingerprint=fingerprint,
        )

    except MatchingAuthorizationError as exc:

        raise MatchingStateError(
            exc.code,
            exc.message,
        ) from exc


# ================================================
# LOAD CURRENT PROFILES
# ================================================

def load_matching_snapshot(
    db: Session,
    job_id: int,
    allow_provisional: bool = False,
) -> MatchingSnapshot:

    resume_id = get_active_resume_id(db)

    if resume_id is None:
        raise MatchingStateError(
            "no_active_resume",
            "Select an active resume first.",
        )

    try:

        resume = get_current_resume_profile(
            db,
            resume_id,
        )

        job = get_current_job_profile(
            db,
            job_id,
        )

    except (
        ProfileStateError,
        JobProfileStateError,
    ) as exc:

        raise MatchingStateError(
            exc.code,
            str(exc),
        ) from exc

    resume_fingerprint = build_profile_fingerprint(
        "resume",
        resume_id,
        resume,
    )

    job_fingerprint = build_profile_fingerprint(
        "job",
        job_id,
        job,
    )

    resume_review = authorize_profile(
        db,
        "resume",
        resume_id,
        resume,
        resume_fingerprint,
        resume.eligible_for_matching,
        allow_provisional,
    )

    job_review = authorize_profile(
        db,
        "job",
        job_id,
        job,
        job_fingerprint,
        job.passes_verification_gate,
        allow_provisional,
    )

    review_context = tuple(
        review
        for review in (resume_review, job_review)
        if review is not None
    )

    return MatchingSnapshot(
        resume_id=resume_id,
        job_id=job_id,
        resume_fingerprint=resume_fingerprint,
        job_fingerprint=job_fingerprint,
        resume_profile=deepcopy(resume.profile_json),
        job_profile=deepcopy(job.profile_json),
        review_context=review_context,
    )


# ================================================
# CACHE KEY
# ================================================

def build_matching_cache_key(
    snapshot: MatchingSnapshot,
    embedding_model: str,
    required_weight: float,
) -> str:

    payload = {
        "resume_id": snapshot.resume_id,
        "job_id": snapshot.job_id,

        "resume_fingerprint":
            snapshot.resume_fingerprint,

        "job_fingerprint":
            snapshot.job_fingerprint,

        "embedding_model": embedding_model,

        "embedding_model_revision":
            EMBEDDING_MODEL_REVISION,

        "embedding_task": "clustering",

        "semantic_threshold":
            DEFAULT_SEMANTIC_THRESHOLD,

        "required_weight": float(required_weight),

        "analysis_mode": snapshot.analysis_mode,

        "review_context": snapshot.review_context,

        "versions": {
            "matching_service":
                MATCHING_SERVICE_VERSION,

            "matching_authorization":
                MATCHING_AUTHORIZATION_VERSION,

            "embedding":
                EMBEDDING_VERSION,

            "normalization":
                SKILL_NORMALIZATION_VERSION,

            "skill_matching":
                SKILL_MATCHING_VERSION,

            "qualification_matching":
                QUALIFICATION_MATCHING_VERSION,

            "compatibility_scoring":
                COMPATIBILITY_SCORING_VERSION,

            "skill_gap_analysis":
                SKILL_GAP_ANALYSIS_VERSION,
        },
    }

    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def find_cached_match(
    db: Session,
    cache_key: str,
) -> ProfileMatch | None:

    statement = select(ProfileMatch).where(
        ProfileMatch.cache_key == cache_key
    )

    return db.execute(
        statement
    ).scalar_one_or_none()


def serialize_match(
    record: ProfileMatch,
    cache_hit: bool,
) -> dict:

    metadata = record.result_json.get(
        "metadata",
        {},
    )

    return {
        "id": record.id,
        "resume_id": record.resume_id,
        "job_id": record.job_id,
        "cache_key": record.cache_key,

        "resume_fingerprint":
            record.resume_fingerprint,

        "job_fingerprint":
            record.job_fingerprint,

        "created_at":
            record.created_at.isoformat(),

        "cache_hit": cache_hit,

        "analysis_mode": metadata.get(
            "analysis_mode",
            "verified_only",
        ),

        "automatic_matching_allowed": False,

        "report": deepcopy(record.result_json),
    }


# ================================================
# PROVISIONAL QUALIFICATION SAFEGUARDS
# ================================================

def apply_provisional_safeguards(
    qualifications,
    snapshot: MatchingSnapshot,
):

    job_issue_codes = {
        code
        for review in snapshot.review_context
        if review["profile_type"] == "job"
        for code in review["issue_codes"]
    }

    ambiguous_levels = bool(
        job_issue_codes & {
            "conflicting_requirement_wording",
            "qualification_sections_not_identified",
        }
    )

    ambiguous_relationships = (
        "complex_skill_context" in job_issue_codes
    )

    skill_groups = []

    for group in qualifications.skill_groups:

        changes = {}

        if ambiguous_levels:

            changes["level"] = "unspecified"

        if ambiguous_relationships:

            changes.update({
                "relationship": "unspecified",
                "status": "uncertain",
                "explanation": (
                    "Skill relationships require "
                    "human clarification."
                ),
            })

        skill_groups.append(
            replace(group, **changes)
        )

    other_requirements = []

    for requirement in qualifications.other_requirements:

        if ambiguous_levels:

            data = dict(requirement.requirement)

            data["level"] = "unspecified"

            requirement = replace(
                requirement,
                level="unspecified",
                requirement=data,
            )

        other_requirements.append(requirement)

    return replace(
        qualifications,
        skill_groups=tuple(skill_groups),
        other_requirements=tuple(other_requirements),
    )


# ================================================
# CALCULATE MATCHING REPORT
# ================================================

def calculate_matching_report(
    snapshot: MatchingSnapshot,
    client: EmbeddingClient,
    required_weight: float,
) -> dict:

    resume = ResumeProfile.model_validate(
        snapshot.resume_profile
    )

    job = JobDescriptionProfile.model_validate(
        snapshot.job_profile
    )

    qualifications = evaluate_qualifications(
        resume_profile=resume,
        job_profile=job,
        client=client,
    )

    if snapshot.analysis_mode == "provisional":

        qualifications = apply_provisional_safeguards(
            qualifications,
            snapshot,
        )

    compatibility = calculate_compatibility(
        qualifications,
        required_weight=required_weight,
    )

    skill_gaps = analyze_skill_gaps_report(
        qualifications
    )

    compatibility_data = asdict(compatibility)

    if snapshot.analysis_mode == "provisional":

        # Never present a definitive score for
        # an incompletely verified profile.

        compatibility_data["score"] = None

        compatibility_data["explanation"] += (
            " This is a provisional analysis "
            "based on retained profile evidence. "
            "Outstanding verification issues remain."
        )

    report = {
        "qualifications": asdict(qualifications),

        "compatibility": compatibility_data,

        "skill_gaps": asdict(skill_gaps),

        "metadata": {
            "embedding_model": client.model,

            "embedding_model_revision":
                EMBEDDING_MODEL_REVISION,

            "semantic_threshold":
                DEFAULT_SEMANTIC_THRESHOLD,

            "required_weight": required_weight,

            "matching_service_version":
                MATCHING_SERVICE_VERSION,

            "authorization_version":
                MATCHING_AUTHORIZATION_VERSION,

            "analysis_mode":
                snapshot.analysis_mode,

            "review_context":
                snapshot.review_context,

            "automatic_matching_allowed": False,
        },
    }

    return json.loads(
        json.dumps(
            report,
            ensure_ascii=False,
            allow_nan=False,
        )
    )


# ================================================
# DATABASE SESSION SAFEGUARD
# ================================================

def ensure_clean_session(db: Session):

    if (
        db.in_transaction()
        or db.new
        or db.dirty
        or db.deleted
    ):

        raise MatchingStateError(
            "session_not_clean",
            "Matching requires a fresh database session.",
        )


# ================================================
# READ MATCHING STATUS AND CACHE
# ================================================

def read_current_match(
    db: Session,
    job_id: int,
    allow_provisional: bool = False,
) -> tuple[dict, dict | None]:

    ensure_clean_session(db)

    client = EmbeddingClient()

    try:

        db.connection().exec_driver_sql(
            "BEGIN IMMEDIATE"
        )

        snapshot = load_matching_snapshot(
            db,
            job_id,
            allow_provisional=allow_provisional,
        )

        key = build_matching_cache_key(
            snapshot,
            client.model,
            DEFAULT_REQUIRED_WEIGHT,
        )

        cached = find_cached_match(db, key)

        status = {
            "allowed": True,
            "resume_id": snapshot.resume_id,
            "job_id": snapshot.job_id,
            "analysis_mode": snapshot.analysis_mode,

            "requires_provisional_consent":
                snapshot.analysis_mode == "provisional",

            "expected_cache_key": key,

            "has_saved_result": cached is not None,

            "review_context":
                snapshot.review_context,

            "blocker": None,

            "automatic_matching_allowed": False,
        }

        result = (
            serialize_match(cached, cache_hit=True)
            if cached is not None
            else None
        )

        db.commit()

        return status, result

    except Exception:

        db.rollback()

        raise


def get_matching_status(
    db: Session,
    job_id: int,
) -> dict:

    try:

        status, _ = read_current_match(
            db,
            job_id,
            allow_provisional=True,
        )

        return status

    except MatchingStateError as exc:

        return {
            "allowed": False,
            "resume_id": None,
            "job_id": job_id,
            "analysis_mode": None,
            "requires_provisional_consent": False,
            "expected_cache_key": None,
            "has_saved_result": False,
            "review_context": [],

            "blocker": {
                "code": exc.code,
                "message": exc.message,
            },

            "automatic_matching_allowed": False,
        }


def get_saved_match(
    db: Session,
    job_id: int,
    allow_provisional: bool = False,
) -> dict | None:

    _, result = read_current_match(
        db,
        job_id,
        allow_provisional=allow_provisional,
    )

    return result


# ================================================
# EXECUTE MATCHING
# ================================================

def match_job(
    db: Session,
    job_id: int,
    client: EmbeddingClient | None = None,
    required_weight: float = DEFAULT_REQUIRED_WEIGHT,
    allow_provisional: bool = False,
    expected_cache_key: str | None = None,
) -> dict:

    if type(job_id) is not int or job_id <= 0:
        raise ValueError("Invalid job ID.")

    if type(allow_provisional) is not bool:
        raise ValueError("Invalid provisional consent.")

    if (
        type(required_weight) not in (int, float)
        or not math.isfinite(required_weight)
        or not 0 < required_weight < 1
    ):
        raise ValueError(
            "Required weight must be between 0 and 1."
        )

    ensure_clean_session(db)

    embedding_client = (
        client
        if client is not None
        else EmbeddingClient()
    )

    # 1. Load current profiles and check cache.

    try:

        db.connection().exec_driver_sql(
            "BEGIN IMMEDIATE"
        )

        snapshot = load_matching_snapshot(
            db,
            job_id,
            allow_provisional=allow_provisional,
        )

        cache_key = build_matching_cache_key(
            snapshot,
            embedding_client.model,
            required_weight,
        )

        if (
            snapshot.analysis_mode == "provisional"
            and expected_cache_key is None
        ):

            raise MatchingStateError(
                "provisional_snapshot_required",
                "Refresh matching status before proceeding.",
            )

        if (
            expected_cache_key is not None
            and expected_cache_key != cache_key
        ):

            raise MatchingStateError(
                "profiles_changed",
                "Matching inputs changed. Refresh status.",
            )

        cached = find_cached_match(
            db,
            cache_key,
        )

        if cached is not None:

            result = serialize_match(
                cached,
                cache_hit=True,
            )

            db.commit()

            return result

        # Release locks before embedding inference.

        db.rollback()

    except Exception:

        db.rollback()

        raise

    # 2. Calculate outside the transaction.

    report = calculate_matching_report(
        snapshot=snapshot,
        client=embedding_client,
        required_weight=required_weight,
    )

    # 3. Recheck authorization and freshness.

    try:

        db.connection().exec_driver_sql(
            "BEGIN IMMEDIATE"
        )

        current_snapshot = load_matching_snapshot(
            db,
            job_id,
            allow_provisional=allow_provisional,
        )

        current_key = build_matching_cache_key(
            current_snapshot,
            embedding_client.model,
            required_weight,
        )

        if current_key != cache_key:

            raise MatchingStateError(
                "profiles_changed",
                "Matching inputs changed during analysis.",
            )

        cached = find_cached_match(
            db,
            cache_key,
        )

        if cached is not None:

            result = serialize_match(
                cached,
                cache_hit=True,
            )

            db.commit()

            return result

        statement = insert(ProfileMatch).values(
            resume_id=snapshot.resume_id,
            job_id=snapshot.job_id,
            resume_fingerprint=snapshot.resume_fingerprint,
            job_fingerprint=snapshot.job_fingerprint,
            cache_key=cache_key,
            result_json=report,
        )

        statement = statement.on_conflict_do_nothing(
            index_elements=["cache_key"]
        )

        execution = db.execute(statement)

        record = find_cached_match(
            db,
            cache_key,
        )

        if record is None:

            raise MatchingStateError(
                "result_not_saved",
                "Matching result could not be saved.",
            )

        result = serialize_match(
            record,
            cache_hit=execution.rowcount == 0,
        )

        db.commit()

        return result

    except Exception:

        db.rollback()

        raise