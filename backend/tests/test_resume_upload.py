

import pytest

from fastapi.testclient import TestClient

from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session

from app.main import app
from app.database import get_db
from app.models import ResumeDocument

from app.services.resume_files import MAX_FILE_SIZE


@pytest.fixture
def resume_client(tmp_path):
    database_path = tmp_path / "test_resumes.db"

    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={
            "check_same_thread": False,
        },
    )

    ResumeDocument.__table__.create(engine)

    def override_get_db():
        with Session(engine) as session:
            yield session

    previous_overrides = (
        app.dependency_overrides.copy()
    )

    app.dependency_overrides[get_db] = (
        override_get_db
    )

    client = TestClient(app)

    try:
        yield client, engine, tmp_path

    finally:
        client.close()

        app.dependency_overrides.clear()

        app.dependency_overrides.update(
            previous_overrides
        )

        engine.dispose()


def upload_pdf(client, filename="resume.pdf"):
    return client.post(
        "/api/v1/resumes/",
        files={
            "file": (
                filename,
                b"%PDF-1.7\nSample resume",
                "application/pdf",
            ),
        },
    )


def test_upload_resume_success(resume_client):
    client, engine, tmp_path = resume_client

    response = upload_pdf(client)

    assert response.status_code == 201

    data = response.json()

    assert data["id"] > 0

    assert data["original_filename"] == "resume.pdf"

    assert data["extension"] == ".pdf"

    assert data["content_type"] == "application/pdf"

    assert data["size_bytes"] > 0

    assert "storage_key" not in data

    assert "sha256" not in data

    with Session(engine) as db:
        document = db.get(
            ResumeDocument,
            data["id"],
        )

        assert document is not None

        path = (
            tmp_path
            / "resumes"
            / document.storage_key
        )

        assert path.is_file()

        assert path.read_bytes() == (
            b"%PDF-1.7\nSample resume"
        )


def test_duplicate_resume_returns_conflict(
    resume_client,
):
    client, engine, tmp_path = resume_client

    first = upload_pdf(client)

    second = upload_pdf(
        client,
        filename="resume_copy.pdf",
    )

    assert first.status_code == 201

    assert second.status_code == 409

    assert (
        second.json()["detail"]["existing_resume_id"]
        == first.json()["id"]
    )

    with Session(engine) as db:
        count = db.scalar(
            select(func.count()).select_from(
                ResumeDocument
            )
        )

        assert count == 1

    assert len(
        list((tmp_path / "resumes").iterdir())
    ) == 1


def test_unsupported_file_returns_bad_request(
    resume_client,
):
    client, _, _ = resume_client

    response = client.post(
        "/api/v1/resumes/",
        files={
            "file": (
                "resume.txt",
                b"Sample resume",
                "text/plain",
            ),
        },
    )

    assert response.status_code == 400


def test_invalid_pdf_returns_bad_request(
    resume_client,
):
    client, _, _ = resume_client

    response = client.post(
        "/api/v1/resumes/",
        files={
            "file": (
                "resume.pdf",
                b"Invalid PDF content",
                "application/pdf",
            ),
        },
    )

    assert response.status_code == 400


def test_oversized_resume_is_rejected(
    resume_client,
):
    client, engine, tmp_path = resume_client

    content = (
        b"%PDF-1.7"
        + b"x" * MAX_FILE_SIZE
    )

    response = client.post(
        "/api/v1/resumes/",
        files={
            "file": (
                "large_resume.pdf",
                content,
                "application/pdf",
            ),
        },
    )

    assert response.status_code == 413

    with Session(engine) as db:
        count = db.scalar(
            select(func.count()).select_from(
                ResumeDocument
            )
        )

        assert count == 0

    assert not (tmp_path / "resumes").exists()


def test_missing_file_returns_validation_error(
    resume_client,
):
    client, _, _ = resume_client

    response = client.post(
        "/api/v1/resumes/"
    )

    assert response.status_code == 422