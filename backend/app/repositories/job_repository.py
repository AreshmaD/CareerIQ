from sqlalchemy import select, or_
from sqlalchemy.orm import Session, selectinload

from app.models import Job, Company


def get_jobs(
    db: Session,
    search: str | None = None,
    category: str | None = None,
    work_type: str | None = None,
    is_active: bool | None = None,
    skip: int = 0,
    limit: int = 100
):

    stmt = (
        select(Job)
        .join(Job.company)
        .options(selectinload(Job.company))
    )

    if search:
        pattern = f"%{search}%"

        stmt = stmt.where(
            or_(
                Job.title.ilike(pattern),
                Job.description.ilike(pattern),
                Company.name.ilike(pattern)
            )
        )

    if category:
        stmt = stmt.where(
            Job.category == category
        )

    if work_type:
        stmt = stmt.where(
            Job.work_type == work_type
        )

    if is_active is not None:
        stmt = stmt.where(
            Job.is_active == is_active
        )

    stmt = (
        stmt
        .order_by(
            Job.posted_at.desc(),
            Job.id.desc()
        )
        .offset(skip)
        .limit(limit)
    )

    return db.scalars(stmt).all()


def get_job_by_id(
    db: Session,
    job_id: int
):

    stmt = (
        select(Job)
        .options(selectinload(Job.company))
        .where(Job.id == job_id)
    )

    return db.scalar(stmt)

def get_job_by_url(db: Session, job_url: str):

    stmt = select(Job).where(
        Job.job_url == job_url
    )

    return db.scalar(stmt)


def create_job(db: Session, data: dict):

    job = Job(**data)

    db.add(job)
    db.flush()

    return job