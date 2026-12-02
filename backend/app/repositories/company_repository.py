from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models import Company


def get_companies(db: Session):

    stmt = select(Company).order_by(Company.name)

    return db.scalars(stmt).all()


def get_company_by_id(db: Session, company_id: int):

    return db.get(Company, company_id)


def get_company_by_name(db: Session, name: str):

    stmt = select(Company).where(
        func.lower(Company.name) == name.lower()
    )

    return db.scalar(stmt)


def create_company(db: Session, data: dict):

    company = Company(**data)

    db.add(company)
    db.flush()

    return company