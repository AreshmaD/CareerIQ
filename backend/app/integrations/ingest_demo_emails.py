import json

from dataclasses import asdict
from pathlib import Path

from sqlalchemy import func, select

from app.database import engine, SessionLocal
from app.email_models import ImportedEmail

from app.integrations.synthetic_email import (
    SyntheticEmailProvider,
)

from app.services.email_ingestion import (
    ingest_emails,
)


def main():

    expected_database = (
        Path(__file__).resolve().parents[2]
        / "data"
        / "demo"
        / "careeriq_demo.db"
    ).resolve()

    database = engine.url.database

    if (
        engine.dialect.name != "sqlite"
        or not database
        or Path(database).resolve()
        != expected_database
    ):

        print(
            "Import blocked: only the CareerIQ "
            "demo database is permitted."
        )

        return 1

    if not expected_database.is_file():

        print(
            "Import blocked: demo database "
            "has not been initialized."
        )

        return 1

    ImportedEmail.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    with SessionLocal() as db:

        result = ingest_emails(
            db,
            SyntheticEmailProvider(),
            limit=120,
        )

        total = db.scalar(
            select(func.count())
            .select_from(ImportedEmail)
        )

    print(
        json.dumps(
            {
                **asdict(result),
                "total_stored": total,
                "mode": "synthetic",
            },
            indent=2,
        )
    )

    return 0


if __name__ == "__main__":

    raise SystemExit(main())
