from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    Integer,
    String,
    Text,
    DateTime,
    Float,
    Boolean,
    ForeignKey,
    Enum as SQLEnum
)
from sqlalchemy.orm import relationship

from app.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class ApplicationStatus(str, Enum):
    APPLIED = "applied"
    SCREENING = "screening"
    ASSESSMENT = "assessment"
    INTERVIEW = "interview"
    OFFER = "offer"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    CLOSED = "closed"


class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False, unique=True)
    website = Column(String(500))
    industry = Column(String(100))

    created_at = Column(DateTime, default=utc_now, nullable=False)

    jobs = relationship("Job", back_populates="company")

class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True)

    company_id = Column(
        Integer,
        ForeignKey("companies.id"),
        nullable=False,
        index=True
    )

    title = Column(String(200), nullable=False)
    category = Column(String(100))
    description = Column(Text)

    location = Column(String(200))
    work_type = Column(String(50))
    employment_type = Column(String(50))

    salary_min = Column(Integer)
    salary_max = Column(Integer)

    source = Column(String(100))
    job_url = Column(String(1000), unique=True)

    posted_at = Column(DateTime)
    deadline = Column(DateTime)

    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(DateTime, default=utc_now, nullable=False)

    company = relationship("Company", back_populates="jobs")

    application = relationship(
        "Application",
        back_populates="job",
        uselist=False
    )


class JobDescriptionProfileRecord(Base):
    __tablename__ = "job_description_profiles"

    __table_args__ = (
        CheckConstraint(
            "length(source_hash) = 64",
            name="ck_job_profile_source_hash",
        ),
        CheckConstraint(
            "length(cache_key) = 64",
            name="ck_job_profile_cache_key",
        ),
        CheckConstraint(
            "verification_status IN "
            "('ok', 'review_required')",
            name="ck_job_profile_verification_status",
        ),
        CheckConstraint(
            "passes_verification_gate = 0 "
            "OR verification_status = 'ok'",
            name="ck_job_profile_verification_gate",
        ),
        CheckConstraint(
            "eligible_for_matching = 0 "
            "OR passes_verification_gate = 1",
            name="ck_job_profile_matching_eligibility",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
    )

    job_id = Column(
        Integer,
        ForeignKey(
            "jobs.id",
            ondelete="CASCADE",
        ),
        unique=True,
        nullable=False,
    )

    source_hash = Column(
        String(64),
        nullable=False,
    )

    cache_key = Column(
        String(64),
        nullable=False,
    )

    model_name = Column(
        String(100),
        nullable=False,
    )

    pipeline_versions = Column(
        JSON,
        nullable=False,
    )

    profile_json = Column(
        JSON,
        nullable=False,
    )

    verification_json = Column(
        JSON,
        nullable=False,
    )

    verification_status = Column(
        String(30),
        nullable=False,
    )

    passes_verification_gate = Column(
        Boolean,
        nullable=False,
        default=False,
    )

    eligible_for_matching = Column(
        Boolean,
        nullable=False,
        default=False,
    )

    parsed_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    job = relationship("Job")

class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True)

    job_id = Column(
        Integer,
        ForeignKey("jobs.id"),
        nullable=False,
        unique=True
    )

    status = Column(
        SQLEnum(ApplicationStatus, create_constraint=True),
        default=ApplicationStatus.APPLIED,
        nullable=False
    )

    priority = Column(
        SQLEnum(Priority, create_constraint=True),
        default=Priority.MEDIUM,
        nullable=False
    )

    applied_at = Column(DateTime, default=utc_now, nullable=False)

    resume_version = Column(String(100))
    notes = Column(Text)

    created_at = Column(DateTime, default=utc_now, nullable=False)

    updated_at = Column(
        DateTime,
        default=utc_now,
        onupdate=utc_now,
        nullable=False
    )

    job = relationship("Job", back_populates="application")

    events = relationship(
        "ApplicationEvent",
        back_populates="application",
        cascade="all, delete-orphan"
    )

    follow_ups = relationship(
        "FollowUp",
        back_populates="application",
        cascade="all, delete-orphan"
    )

class ApplicationEvent(Base):
    __tablename__ = "application_events"

    id = Column(Integer, primary_key=True)

    application_id = Column(
        Integer,
        ForeignKey("applications.id"),
        nullable=False,
        index=True
    )

    old_status = Column(
        SQLEnum(ApplicationStatus, create_constraint=True),
        nullable=True
    )

    new_status = Column(
        SQLEnum(ApplicationStatus, create_constraint=True),
        nullable=False
    )

    event_at = Column(DateTime, default=utc_now, nullable=False)
    notes = Column(Text)

    source = Column(String(50), default="manual")

    application = relationship(
        "Application",
        back_populates="events"
    )

class FollowUp(Base):
    __tablename__ = "follow_ups"

    id = Column(Integer, primary_key=True)

    application_id = Column(
        Integer,
        ForeignKey("applications.id"),
        nullable=False,
        index=True
    )

    task = Column(String(300), nullable=False)
    due_at = Column(DateTime, nullable=False)

    completed = Column(Boolean, default=False, nullable=False)
    completed_at = Column(DateTime)

    notes = Column(Text)

    created_at = Column(DateTime, default=utc_now, nullable=False)

    application = relationship(
        "Application",
        back_populates="follow_ups"
    )

class ResumeDocument(Base):
    __tablename__ = "resume_documents"

    __table_args__ = (
        CheckConstraint(
            "size_bytes > 0 AND size_bytes <= 10485760",
            name="ck_resume_document_size",
        ),
        CheckConstraint(
            "length(sha256) = 64",
            name="ck_resume_document_sha256",
        ),
        CheckConstraint(
            "("
            "extension = '.pdf' "
            "AND content_type = 'application/pdf'"
            ") OR ("
            "extension = '.docx' "
            "AND content_type = "
            "'application/vnd.openxmlformats-officedocument"
            ".wordprocessingml.document'"
            ")",
            name="ck_resume_document_type",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
    )

    original_filename = Column(
        String(255),
        nullable=False,
    )

    storage_key = Column(
        String(64),
        unique=True,
        nullable=False,
    )

    extension = Column(
        String(5),
        nullable=False,
    )

    content_type = Column(
        String(100),
        nullable=False,
    )

    size_bytes = Column(
        Integer,
        nullable=False,
    )

    sha256 = Column(
        String(64),
        unique=True,
        nullable=False,
    )

    created_at = Column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

class ResumeExtraction(Base):
    __tablename__ = "resume_extractions"

    __table_args__ = (
        CheckConstraint(
            "length(source_sha256) = 64",
            name="ck_extraction_source_hash",
        ),
        CheckConstraint(
            "source_format IN ('pdf', 'docx')",
            name="ck_extraction_source_format",
        ),
        CheckConstraint(
            "quality_status IN ('ok', 'review_required')",
            name="ck_extraction_quality_status",
        ),
        CheckConstraint(
            "raw_character_count > 0 "
            "AND character_count > 0 "
            "AND word_count > 0",
            name="ck_extraction_text_counts",
        ),
        CheckConstraint(
            "alphanumeric_ratio >= 0 "
            "AND alphanumeric_ratio <= 1",
            name="ck_extraction_alphanumeric_ratio",
        ),
        CheckConstraint(
            "("
            "source_format = 'pdf' "
            "AND page_count IS NOT NULL "
            "AND pages_with_text IS NOT NULL "
            "AND page_count > 0 "
            "AND pages_with_text > 0 "
            "AND pages_with_text <= page_count"
            ") OR ("
            "source_format = 'docx' "
            "AND page_count IS NULL "
            "AND pages_with_text IS NULL"
            ")",
            name="ck_extraction_page_counts",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
    )

    resume_id = Column(
        Integer,
        ForeignKey(
            "resume_documents.id",
            ondelete="CASCADE",
        ),
        unique=True,
        nullable=False,
    )

    source_sha256 = Column(
        String(64),
        nullable=False,
    )

    pipeline_version = Column(
        String(20),
        nullable=False,
    )

    raw_text = Column(
        Text,
        nullable=False,
    )

    normalized_text = Column(
        Text,
        nullable=False,
    )

    source_format = Column(
        String(10),
        nullable=False,
    )

    extraction_method = Column(
        String(50),
        nullable=False,
    )

    page_count = Column(
        Integer,
        nullable=True,
    )

    pages_with_text = Column(
        Integer,
        nullable=True,
    )

    raw_character_count = Column(
        Integer,
        nullable=False,
    )

    character_count = Column(
        Integer,
        nullable=False,
    )

    word_count = Column(
        Integer,
        nullable=False,
    )

    alphanumeric_ratio = Column(
        Float,
        nullable=False,
    )

    quality_status = Column(
        String(30),
        nullable=False,
    )

    quality_warnings = Column(
        JSON,
        nullable=False,
        default=list,
    )

    extracted_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

class ResumeProfileRecord(Base):
    __tablename__ = "resume_profiles"

    __table_args__ = (
        CheckConstraint(
            "length(cache_key) = 64",
            name="ck_profile_cache_key",
        ),
        CheckConstraint(
            "verification_status IN "
            "('ok', 'review_required')",
            name="ck_profile_verification_status",
        ),
        CheckConstraint(
            "eligible_for_matching = 0 "
            "OR verification_status = 'ok'",
            name="ck_profile_matching_eligibility",
        ),
    )

    id = Column(Integer, primary_key=True)

    extraction_id = Column(
        Integer,
        ForeignKey(
            "resume_extractions.id",
            ondelete="CASCADE",
        ),
        unique=True,
        nullable=False,
    )

    cache_key = Column(
        String(64),
        nullable=False,
    )

    model_name = Column(
        String(100),
        nullable=False,
    )

    schema_version = Column(
        String(20),
        nullable=False,
    )

    prompt_version = Column(
        String(20),
        nullable=False,
    )

    verification_version = Column(
        String(20),
        nullable=False,
    )

    profile_json = Column(
        JSON,
        nullable=False,
    )

    verification_json = Column(
        JSON,
        nullable=False,
    )

    verification_status = Column(
        String(30),
        nullable=False,
    )

    eligible_for_matching = Column(
        Boolean,
        nullable=False,
        default=False,
    )

    parsed_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

class ActiveResumeSelection(Base):

    __tablename__ = "active_resume_selection"

    __table_args__ = (
        CheckConstraint(
            "id = 1",
            name="ck_active_resume_singleton",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        default=1,
    )

    resume_id = Column(
        Integer,
        ForeignKey(
            "resume_documents.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )