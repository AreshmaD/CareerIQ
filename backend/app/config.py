import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"

APP_NAME = "CareerIQ"
APP_VERSION = "0.1.0"

APP_ENV = os.getenv("CAREERIQ_ENV", "development")

if APP_ENV == "development":
    DATABASE_PATH = DATA_DIR / "demo" / "careeriq_demo.db"
elif APP_ENV == "production":
    DATABASE_PATH = DATA_DIR / "private" / "careeriq.db"
else:
    raise ValueError(f"Invalid environment: {APP_ENV}")

DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

DATABASE_URL = f"sqlite:///{DATABASE_PATH}"