from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.schemas.company import CompanyCreate
from app.schemas.job import JobCreate

from app.repositories import (
    company_repository,
    job_repository
)


class DuplicateRecordError(Exception):
    pass


class RecordNotFoundError(Exception):
    pass


def create_company(db: Session, payload: CompanyCreate):

    existing = company_repository.get_company_by_name(
        db, payload.name
    )

    if existing:
        raise DuplicateRecordError(
            "Company already exists"
        )

    data = payload.model_dump()

    if payload.website is not None:
        data["website"] = str(payload.website)

    try:
        company = company_repository.create_company(
            db, data
        )

        db.commit()
        db.refresh(company)

        return company

    except IntegrityError as exc:

        db.rollback()

        raise DuplicateRecordError(
            "Company conflicts with an existing record"
        ) from exc


def create_job(db: Session, payload: JobCreate):

    company = company_repository.get_company_by_id(
        db, payload.company_id
    )

    if company is None:
        raise RecordNotFoundError(
            "Company not found"
        )

    data = payload.model_dump()

    if payload.job_url is not None:

        job_url = str(payload.job_url)

        existing = job_repository.get_job_by_url(
            db, job_url
        )

        if existing:
            raise DuplicateRecordError(
                "Job posting already exists"
            )

        data["job_url"] = job_url

    try:
        job = job_repository.create_job(db, data)

        db.commit()
        db.refresh(job)

        return job

    except IntegrityError as exc:

        db.rollback()

        raise DuplicateRecordError(
            "Job conflicts with an existing record"
        ) from exc