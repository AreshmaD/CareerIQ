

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

def test_list_and_retrieve_resume(resume_client):
    client, _, _ = resume_client

    uploaded = upload_pdf(client).json()

    response = client.get(
        "/api/v1/resumes/"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1

    data = response.json()[0]

    assert data["id"] == uploaded["id"]
    assert "storage_key" not in data
    assert "sha256" not in data

    detail = client.get(
        f"/api/v1/resumes/{uploaded['id']}"
    )

    assert detail.status_code == 200
    assert detail.json() == data


def test_resume_list_pagination(resume_client):
    client, _, _ = resume_client

    for index in range(3):
        response = client.post(
            "/api/v1/resumes/",
            files={
                "file": (
                    f"resume_{index}.pdf",
                    f"%PDF-1.7\nResume {index}".encode(),
                    "application/pdf",
                ),
            },
        )

        assert response.status_code == 201

    first_page = client.get(
        "/api/v1/resumes/?skip=0&limit=2"
    )

    second_page = client.get(
        "/api/v1/resumes/?skip=2&limit=2"
    )

    assert first_page.status_code == 200
    assert second_page.status_code == 200

    assert len(first_page.json()) == 2
    assert len(second_page.json()) == 1

    first_ids = {
        item["id"]
        for item in first_page.json()
    }

    second_ids = {
        item["id"]
        for item in second_page.json()
    }

    assert first_ids.isdisjoint(second_ids)


@pytest.mark.parametrize(
    "method, endpoint",
    [
        ("GET", "/api/v1/resumes/999999"),
        ("GET", "/api/v1/resumes/999999/download"),
        ("DELETE", "/api/v1/resumes/999999"),
    ],
)
def test_missing_resume_returns_404(
    resume_client,
    method,
    endpoint,
):
    client, _, _ = resume_client

    response = client.request(
        method,
        endpoint,
    )

    assert response.status_code == 404


def test_download_resume(resume_client):
    client, _, _ = resume_client

    uploaded = upload_pdf(client).json()

    response = client.get(
        f"/api/v1/resumes/{uploaded['id']}/download"
    )

    assert response.status_code == 200

    assert response.content == (
        b"%PDF-1.7\nSample resume"
    )

    assert response.headers["content-type"] == (
        "application/pdf"
    )

    assert "attachment" in (
        response.headers["content-disposition"]
    )

    assert "resume.pdf" in (
        response.headers["content-disposition"]
    )

    assert response.headers["cache-control"] == (
        "no-store"
    )


def test_corrupted_resume_cannot_be_downloaded(
    resume_client,
):
    client, engine, tmp_path = resume_client

    uploaded = upload_pdf(client).json()

    with Session(engine) as db:
        document = db.get(
            ResumeDocument,
            uploaded["id"],
        )

        path = (
            tmp_path
            / "resumes"
            / document.storage_key
        )

    # Corrupt the stored file.

    path.write_bytes(b"Modified document")

    response = client.get(
        f"/api/v1/resumes/{uploaded['id']}/download"
    )

    assert response.status_code == 500

    assert response.json()["detail"] == (
        "Unable to retrieve stored resume."
    )


def test_delete_resume(resume_client):
    client, engine, tmp_path = resume_client

    uploaded = upload_pdf(client).json()

    with Session(engine) as db:
        document = db.get(
            ResumeDocument,
            uploaded["id"],
        )

        path = (
            tmp_path
            / "resumes"
            / document.storage_key
        )

    assert path.exists()

    response = client.delete(
        f"/api/v1/resumes/{uploaded['id']}"
    )

    assert response.status_code == 204
    assert response.content == b""

    assert not path.exists()

    with Session(engine) as db:
        assert db.get(
            ResumeDocument,
            uploaded["id"],
        ) is None

    assert list(
        (tmp_path / "resumes").iterdir()
    ) == []

    assert client.get(
        "/api/v1/resumes/"
    ).json() == []

    # Re-uploading identical content is allowed.

    assert upload_pdf(client).status_code == 201


def test_delete_resume_with_missing_file(
    resume_client,
):
    client, engine, tmp_path = resume_client

    uploaded = upload_pdf(client).json()

    with Session(engine) as db:
        document = db.get(
            ResumeDocument,
            uploaded["id"],
        )

        path = (
            tmp_path
            / "resumes"
            / document.storage_key
        )

    path.unlink()

    response = client.delete(
        f"/api/v1/resumes/{uploaded['id']}"
    )

    assert response.status_code == 204

    with Session(engine) as db:
        assert db.get(
            ResumeDocument,
            uploaded["id"],
        ) is None
