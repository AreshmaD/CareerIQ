from datetime import date

import pytest

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database import enable_foreign_keys
from scripts import seed_database as seeder


@pytest.fixture
def db(tmp_path, monkeypatch):

    database_path = tmp_path / "careeriq_test.db"

    test_engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False}
    )

    event.listen(
        test_engine,
        "connect",
        enable_foreign_keys
    )

    TestSession = sessionmaker(
        bind=test_engine,
        autoflush=False
    )

    monkeypatch.setattr(
        seeder, "engine", test_engine
    )

    monkeypatch.setattr(
        seeder, "SessionLocal", TestSession
    )

    monkeypatch.setattr(
        seeder, "APP_ENV", "development"
    )

    try:
        seeder.seed_database(date(2026, 12, 1))

        with TestSession() as session:
            yield session

    finally:
        test_engine.dispose()