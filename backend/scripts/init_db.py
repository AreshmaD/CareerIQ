from sqlalchemy import inspect

from app.database import Base, engine
from app.config import DATABASE_PATH, APP_ENV
from app import models


def init_db():
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    tables = inspector.get_table_names()

    print("CareerIQ database initialized successfully!")
    print(f"Environment: {APP_ENV}")
    print(f"Database: {DATABASE_PATH}")

    print("\nCreated tables:")

    for table in tables:
        print(f"  - {table}")


if __name__ == "__main__":
    init_db()