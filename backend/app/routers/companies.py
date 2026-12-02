from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db

from app.schemas.company import CompanyCreate
from app.schemas.job import CompanyResponse

from app.repositories import company_repository
from app.services import catalog_service


router = APIRouter(
    prefix="/companies",
    tags=["Companies"]
)


@router.get("/", response_model=list[CompanyResponse])
def list_companies(
    db: Session = Depends(get_db)
):

    return company_repository.get_companies(db)


@router.post(
    "/",
    response_model=CompanyResponse,
    status_code=201
)
def create_company(
    payload: CompanyCreate,
    db: Session = Depends(get_db)
):

    try:
        return catalog_service.create_company(
            db, payload
        )

    except catalog_service.DuplicateRecordError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc)
        ) from exc