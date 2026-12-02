from fastapi import APIRouter, Depends

from sqlalchemy.orm import Session

from app.database import get_db

from app.schemas.analytics import (
    AnalyticsOverviewResponse
)

from app.services import analytics_service


router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"]
)


@router.get(
    "/overview",
    response_model=AnalyticsOverviewResponse
)
def get_overview(
    db: Session = Depends(get_db)
):

    return analytics_service.get_overview(db)