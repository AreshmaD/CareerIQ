from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import APP_NAME, APP_VERSION, APP_ENV
from app.routers import jobs, applications, companies, follow_ups, analytics, resumes
from app.routers.profiles import router as profiles_router
from app.routers.matching import (
    router as matching_router,
)
app = FastAPI(
    title=f"{APP_NAME} API",
    description=(
        "AI-powered job search and "
        "application intelligence system"
    ),
    version=APP_VERSION
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=["*"],
)


app.include_router(
    jobs.router,
    prefix="/api/v1"
)

app.include_router(
    applications.router,
    prefix="/api/v1"
)

app.include_router(
    companies.router,
    prefix="/api/v1"
)

app.include_router(
    follow_ups.router,
    prefix="/api/v1"
)

app.include_router(
    analytics.router,
    prefix="/api/v1"
)

app.include_router(
    resumes.router,
    prefix="/api/v1",
)

app.include_router(
    profiles_router,
    prefix="/api/v1",
)
app.include_router(
    matching_router,
    prefix="/api/v1",
)

@app.get("/")
def root():

    return {
        "application": APP_NAME,
        "version": APP_VERSION,
        "environment": APP_ENV,
        "status": "running"
    }


@app.get("/health")
def health_check():

    return {"status": "healthy"}

