from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    CheckConstraint,
    Column,
    Integer,
    String,
    Text,
    DateTime,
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