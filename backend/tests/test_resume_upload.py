
import io
import pytest

from pathlib import Path
from urllib.parse import quote
from zipfile import ZipFile


from fastapi.testclient import TestClient

from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session

from app.main import app
from app.database import get_db
from app.models import ResumeDocument, ResumeProfileRecord

from app.services.resume_files import MAX_FILE_SIZE
from app.services import resume_storage

from docx import Document

from sqlalchemy import event

from app.models import ResumeExtraction

from app.ai import resume_verifier

from app.ai.ollama_client import OllamaError

from app.ai.resume_schemas import (
    ResumeProfile as AIResumeProfile,
)

from app.services import resume_extraction, resume_profile

from app.services.document_extraction import (
    DocumentExtractionError,
)

@pytest.fixture
def resume_client(tmp_path):
    database_path = tmp_path / "test_resumes.db"

    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={
            "check_same_thread": False,
        },
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(
        connection,
        connection_record,
    ):
        connection.execute(
            "PRAGMA foreign_keys=ON"
        )
        
    ResumeDocument.__table__.create(engine)
    ResumeExtraction.__table__.create(engine)
    ResumeProfileRecord.__table__.create(engine)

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

def make_test_docx():
    buffer = io.BytesIO()

    with ZipFile(buffer, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            "<Types/>",
        )

        archive.writestr(
            "word/document.xml",
            "<document>Sample resume</document>",
        )

    return buffer.getvalue()


def test_docx_upload_and_download(resume_client):
    client, _, _ = resume_client

    content = make_test_docx()

    content_type = (
        "application/vnd.openxmlformats-officedocument"
        ".wordprocessingml.document"
    )

    uploaded = client.post(
        "/api/v1/resumes/",
        files={
            "file": (
                "sample_resume.docx",
                content,
                content_type,
            ),
        },
    )

    assert uploaded.status_code == 201

    data = uploaded.json()

    assert data["extension"] == ".docx"
    assert data["content_type"] == content_type
    assert data["size_bytes"] == len(content)

    downloaded = client.get(
        f"/api/v1/resumes/{data['id']}/download"
    )

    assert downloaded.status_code == 200
    assert downloaded.content == content
    assert downloaded.headers["content-type"] == content_type

def test_unicode_resume_filename(resume_client):
    client, _, _ = resume_client

    filename = "Résumé – Data Analyst.pdf"

    uploaded = upload_pdf(
        client,
        filename=filename,
    )

    assert uploaded.status_code == 201

    data = uploaded.json()

    assert data["original_filename"] == filename

    downloaded = client.get(
        f"/api/v1/resumes/{data['id']}/download"
    )

    assert downloaded.status_code == 200

    disposition = downloaded.headers[
        "content-disposition"
    ]

    encoded_filename = quote(
        filename,
        safe="",
    )

    assert (
        f"filename*=UTF-8''{encoded_filename}"
        in disposition
    )

@pytest.mark.parametrize(
    "params",
    [
        {"skip": -1},
        {"limit": 0},
        {"limit": 101},
        {"skip": "invalid"},
    ],
)
def test_invalid_resume_pagination(
    resume_client,
    params,
):
    client, _, _ = resume_client

    response = client.get(
        "/api/v1/resumes/",
        params=params,
    )

    assert response.status_code == 422

@pytest.mark.parametrize(
    "resume_id",
    [
        "0",
        "-1",
        "invalid",
    ],
)
def test_invalid_resume_id(
    resume_client,
    resume_id,
):
    client, _, _ = resume_client

    response = client.get(
        f"/api/v1/resumes/{resume_id}"
    )

    assert response.status_code == 422

def test_resume_symlink_is_rejected(resume_client):
    client, engine, tmp_path = resume_client

    uploaded = upload_pdf(client)

    assert uploaded.status_code == 201

    resume_id = uploaded.json()["id"]

    with Session(engine) as db:
        document = db.get(
            ResumeDocument,
            resume_id,
        )

        path = (
            tmp_path
            / "resumes"
            / document.storage_key
        )

    target = tmp_path / "protected_file.txt"

    target.write_bytes(
        b"Protected document content"
    )

    path.unlink()
    path.symlink_to(target)

    download = client.get(
        f"/api/v1/resumes/{resume_id}/download"
    )

    assert download.status_code == 500

    deletion = client.delete(
        f"/api/v1/resumes/{resume_id}"
    )

    assert deletion.status_code == 500

    assert path.is_symlink()

    assert target.read_bytes() == (
        b"Protected document content"
    )

    with Session(engine) as db:
        assert db.get(
            ResumeDocument,
            resume_id,
        ) is not None

def test_upload_storage_failure(
    resume_client,
    monkeypatch,
):
    client, engine, tmp_path = resume_client

    def failing_write(*args, **kwargs):
        raise OSError(
            "Simulated disk write failure"
        )

    monkeypatch.setattr(
        resume_storage,
        "_write_file",
        failing_write,
    )

    response = upload_pdf(client)

    assert response.status_code == 500

    assert response.json()["detail"] == (
        "Unable to store resume."
    )

    with Session(engine) as db:
        count = db.scalar(
            select(func.count()).select_from(
                ResumeDocument
            )
        )

        assert count == 0

    storage_dir = tmp_path / "resumes"

    assert list(storage_dir.iterdir()) == []

def test_delete_cleanup_failure(
    resume_client,
    monkeypatch,
):
    client, engine, tmp_path = resume_client

    uploaded = upload_pdf(client)

    assert uploaded.status_code == 201

    resume_id = uploaded.json()["id"]

    original_unlink = Path.unlink

    def failing_unlink(self, *args, **kwargs):
        if self.name.startswith(".deleting-"):
            raise OSError(
                "Simulated cleanup failure"
            )

        return original_unlink(
            self,
            *args,
            **kwargs,
        )

    with monkeypatch.context() as patch:
        patch.setattr(
            Path,
            "unlink",
            failing_unlink,
        )

        response = client.delete(
            f"/api/v1/resumes/{resume_id}"
        )

    assert response.status_code == 500

    assert "metadata was deleted" in (
        response.json()["detail"]
    )

    with Session(engine) as db:
        assert db.get(
            ResumeDocument,
            resume_id,
        ) is None

    assert client.get(
        f"/api/v1/resumes/{resume_id}"
    ).status_code == 404

    remaining_files = list(
        (tmp_path / "resumes").iterdir()
    )

    assert len(remaining_files) == 1

    temporary_file = remaining_files[0]

    assert temporary_file.name.startswith(
        ".deleting-"
    )

    assert temporary_file.read_bytes() == (
        b"%PDF-1.7\nSample resume"
    )

    # Clean up the simulated orphaned file.
    temporary_file.unlink()

def test_resume_delete_cors(resume_client):
    client, _, _ = resume_client

    response = client.options(
        "/api/v1/resumes/1",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "DELETE",
        },
    )

    assert response.status_code == 200

    assert (
        response.headers[
            "access-control-allow-origin"
        ]
        == "http://localhost:5173"
    )

    allowed_methods = response.headers[
        "access-control-allow-methods"
    ]

    assert "DELETE" in allowed_methods

def upload_extractable_resume(client):
    document = Document()

    document.add_heading(
        "Jordan Example",
        level=1,
    )

    document.add_paragraph(
        "Associate Data Analyst"
    )

    document.add_paragraph(
        "Technical Skills: Python   SQL"
    )

    document.add_paragraph(
        "Experienced in developing dashboards, "
        "analyzing customer transactions, "
        "building machine learning models "
        "and supporting business decisions "
        "through data-driven insights."
    )

    buffer = io.BytesIO()

    document.save(buffer)

    response = client.post(
        "/api/v1/resumes/",
        files={
            "file": (
                "extractable_resume.docx",
                buffer.getvalue(),
                (
                    "application/vnd.openxmlformats-"
                    "officedocument.wordprocessingml.document"
                ),
            ),
        },
    )

    assert response.status_code == 201

    return response.json()["id"]

def test_extract_and_retrieve_resume_api(
    resume_client,
):
    client, _, _ = resume_client

    resume_id = upload_extractable_resume(
        client
    )

    response = client.post(
        f"/api/v1/resumes/{resume_id}/extract"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["resume_id"] == resume_id
    assert data["source_format"] == "docx"

    assert "Jordan Example" in (
        data["normalized_text"]
    )

    assert "Python SQL" in (
        data["normalized_text"]
    )

    assert data["quality_status"] == "ok"
    assert data["quality_warnings"] == []

    assert data["character_count"] == len(
        data["normalized_text"]
    )

    assert "source_sha256" not in data
    assert "storage_key" not in data
    assert "raw_text" not in data

    assert response.headers["cache-control"] == (
        "no-store"
    )

    retrieved = client.get(
        f"/api/v1/resumes/{resume_id}/extraction"
    )

    assert retrieved.status_code == 200
    assert retrieved.json() == data

    assert retrieved.headers["cache-control"] == (
        "no-store"
    )

def test_extraction_api_reuses_cache(
    resume_client,
    monkeypatch,
):
    client, _, _ = resume_client

    resume_id = upload_extractable_resume(
        client
    )

    endpoint = (
        f"/api/v1/resumes/{resume_id}/extract"
    )

    first = client.post(endpoint)

    assert first.status_code == 200

    def unexpected_extraction(*args, **kwargs):
        pytest.fail(
            "Cached result should be reused."
        )

    monkeypatch.setattr(
        resume_extraction,
        "prepare_document",
        unexpected_extraction,
    )

    second = client.post(endpoint)

    assert second.status_code == 200
    assert second.json() == first.json()

def test_force_extraction_api(
    resume_client,
    monkeypatch,
):
    client, engine, _ = resume_client

    resume_id = upload_extractable_resume(
        client
    )

    endpoint = (
        f"/api/v1/resumes/{resume_id}/extract"
    )

    first = client.post(endpoint)

    assert first.status_code == 200

    original_prepare = (
        resume_extraction.prepare_document
    )

    calls = []

    def tracked_prepare(*args, **kwargs):
        calls.append(True)

        return original_prepare(
            *args,
            **kwargs,
        )

    monkeypatch.setattr(
        resume_extraction,
        "prepare_document",
        tracked_prepare,
    )

    second = client.post(
        endpoint,
        params={"force": True},
    )

    assert second.status_code == 200
    assert len(calls) == 1

    assert second.json()["id"] == (
        first.json()["id"]
    )

    with Session(engine) as db:
        count = db.scalar(
            select(func.count()).select_from(
                ResumeExtraction
            )
        )

        assert count == 1

def test_extraction_not_found(resume_client):
    client, _, _ = resume_client

    resume_id = upload_extractable_resume(
        client
    )

    response = client.get(
        f"/api/v1/resumes/{resume_id}/extraction"
    )

    assert response.status_code == 404

    assert response.json()["detail"]["code"] == (
        "extraction_not_found"
    )

@pytest.mark.parametrize(
    "method, suffix",
    [
        ("POST", "extract"),
        ("GET", "extraction"),
    ],
)
def test_extraction_missing_resume(
    resume_client,
    method,
    suffix,
):
    client, _, _ = resume_client

    response = client.request(
        method,
        f"/api/v1/resumes/999999/{suffix}",
    )

    assert response.status_code == 404

    assert response.json()["detail"]["code"] == (
        "resume_not_found"
    )

def test_invalid_force_parameter(
    resume_client,
):
    client, _, _ = resume_client

    resume_id = upload_extractable_resume(
        client
    )

    response = client.post(
        f"/api/v1/resumes/{resume_id}/extract",
        params={"force": "invalid"},
    )

    assert response.status_code == 422

def test_invalid_document_extraction_api(
    resume_client,
):
    client, engine, _ = resume_client

    uploaded = upload_pdf(client)

    assert uploaded.status_code == 201

    resume_id = uploaded.json()["id"]

    response = client.post(
        f"/api/v1/resumes/{resume_id}/extract"
    )

    assert response.status_code == 422

    assert response.json()["detail"]["code"] == (
        "pdf_extraction_failed"
    )

    with Session(engine) as db:
        count = db.scalar(
            select(func.count()).select_from(
                ResumeExtraction
            )
        )

        assert count == 0

def test_failed_extraction_refresh_api(
    resume_client,
    monkeypatch,
):
    client, _, _ = resume_client

    resume_id = upload_extractable_resume(
        client
    )

    endpoint = (
        f"/api/v1/resumes/{resume_id}/extract"
    )

    first = client.post(endpoint)

    assert first.status_code == 200

    def failing_prepare(*args, **kwargs):
        raise DocumentExtractionError(
            "simulated_failure",
            "Simulated extraction failure.",
        )

    monkeypatch.setattr(
        resume_extraction,
        "prepare_document",
        failing_prepare,
    )

    failed = client.post(
        endpoint,
        params={"force": True},
    )

    assert failed.status_code == 422

    retrieved = client.get(
        f"/api/v1/resumes/{resume_id}/extraction"
    )

    assert retrieved.status_code == 200

    assert retrieved.json() == first.json()

def test_resume_deletion_removes_extraction_api(
    resume_client,
):
    client, engine, _ = resume_client

    resume_id = upload_extractable_resume(
        client
    )

    extracted = client.post(
        f"/api/v1/resumes/{resume_id}/extract"
    )

    assert extracted.status_code == 200

    deleted = client.delete(
        f"/api/v1/resumes/{resume_id}"
    )

    assert deleted.status_code == 204

    response = client.get(
        f"/api/v1/resumes/{resume_id}/extraction"
    )

    assert response.status_code == 404

    with Session(engine) as db:
        count = db.scalar(
            select(func.count()).select_from(
                ResumeExtraction
            )
        )

        assert count == 0

def test_corrupted_file_extraction_api(
    resume_client,
):
    client, engine, tmp_path = resume_client

    resume_id = upload_extractable_resume(
        client
    )

    with Session(engine) as db:
        document = db.get(
            ResumeDocument,
            resume_id,
        )

        path = (
            tmp_path
            / "resumes"
            / document.storage_key
        )

    path.write_bytes(
        b"Corrupted document content"
    )

    response = client.post(
        f"/api/v1/resumes/{resume_id}/extract"
    )

    assert response.status_code == 500

    assert response.json()["detail"]["code"] == (
        "extraction_failed"
    )

    with Session(engine) as db:
        count = db.scalar(
            select(func.count()).select_from(
                ResumeExtraction
            )
        )

        assert count == 0

@pytest.fixture
def profile_client(
    resume_client,
    monkeypatch,
):
    client, engine, _ = resume_client

    monkeypatch.setenv(
        "CAREERIQ_OLLAMA_MODEL",
        "gpt-oss:20b",
    )

    resume_id = upload_extractable_resume(
        client
    )

    extracted = client.post(
        f"/api/v1/resumes/{resume_id}/extract"
    )

    assert extracted.status_code == 200

    calls = []

    def fake_parse(text, client=None):
        calls.append(True)

        profile = AIResumeProfile.model_validate({
            "contact": {
                "full_name": {
                    "value": "Jordan Example",
                    "evidence": "Jordan Example",
                },
                "email": None,
                "phone": None,
                "location": None,
                "linkedin": None,
                "github": None,
                "portfolio": None,
            },
            "headline": {
                "value": "Associate Data Analyst",
                "evidence": "Associate Data Analyst",
            },
            "summary": None,
            "skills": [
                {
                    "value": "Python",
                    "evidence": "Python SQL",
                },
                {
                    "value": "SQL",
                    "evidence": "Python SQL",
                },
            ],
            "work_experience": [],
            "education": [],
            "projects": [],
            "certifications": [],
            "languages": [],
        })

        return resume_verifier.verify_resume_profile(
            profile,
            text,
        )

    monkeypatch.setattr(
        resume_profile,
        "parse_and_verify_resume",
        fake_parse,
    )

    return client, engine, resume_id, calls

def test_profile_persistence_and_cache(
    profile_client,
):
    client, engine, resume_id, calls = profile_client

    endpoint = f"/api/v1/resumes/{resume_id}/parse"

    first = client.post(endpoint)

    assert first.status_code == 200

    data = first.json()

    assert data["model_name"] == "gpt-oss:20b"

    assert data["verification_status"] == "ok"

    assert data["eligible_for_matching"] is True

    assert data["verification_json"]["retention_rate"] == 1.0

    assert "cache_key" not in data

    assert first.headers["cache-control"] == "no-store"

    skills = data["profile_json"]["skills"]

    assert [item["value"] for item in skills] == [
        "Python",
        "SQL",
    ]

    retrieved = client.get(
        f"/api/v1/resumes/{resume_id}/profile"
    )

    assert retrieved.status_code == 200

    assert retrieved.json() == data

    assert retrieved.headers["cache-control"] == "no-store"

    cached = client.post(endpoint)

    assert cached.status_code == 200

    assert cached.json() == data

    assert len(calls) == 1

    with Session(engine) as db:
        count = db.scalar(
            select(func.count()).select_from(
                ResumeProfileRecord
            )
        )

        assert count == 1

def test_force_resume_parsing(profile_client):
    client, engine, resume_id, calls = profile_client

    endpoint = f"/api/v1/resumes/{resume_id}/parse"

    first = client.post(endpoint)

    second = client.post(
        endpoint,
        params={"force": True},
    )

    assert first.status_code == 200

    assert second.status_code == 200

    assert len(calls) == 2

    assert first.json()["id"] == second.json()["id"]

    with Session(engine) as db:
        count = db.scalar(
            select(func.count()).select_from(
                ResumeProfileRecord
            )
        )

        assert count == 1

@pytest.mark.parametrize(
    "method, suffix",
    [
        ("POST", "parse"),
        ("GET", "profile"),
    ],
)
def test_profile_missing_resume(
    profile_client,
    method,
    suffix,
):
    client, _, _, calls = profile_client

    response = client.request(
        method,
        f"/api/v1/resumes/999999/{suffix}",
    )

    assert response.status_code == 404

    assert response.json()["detail"]["code"] == (
        "resume_not_found"
    )

    assert calls == []


def test_profile_requires_extraction(
    resume_client,
    monkeypatch,
):
    client, _, _ = resume_client

    monkeypatch.setenv(
        "CAREERIQ_OLLAMA_MODEL",
        "gpt-oss:20b",
    )

    resume_id = upload_extractable_resume(
        client
    )

    response = client.post(
        f"/api/v1/resumes/{resume_id}/parse"
    )

    assert response.status_code == 409

    assert response.json()["detail"]["code"] == (
        "extraction_required"
    )


def test_profile_not_found(profile_client):
    client, _, resume_id, calls = profile_client

    response = client.get(
        f"/api/v1/resumes/{resume_id}/profile"
    )

    assert response.status_code == 404

    assert response.json()["detail"]["code"] == (
        "profile_not_found"
    )

    assert calls == []

def change_extraction_text(engine, resume_id):
    with Session(engine) as db:
        extraction = db.scalar(
            select(ResumeExtraction).where(
                ResumeExtraction.resume_id == resume_id
            )
        )

        extraction.normalized_text += (
            "\nAdditional project information."
        )

        extraction.character_count = len(
            extraction.normalized_text
        )

        extraction.word_count = len(
            extraction.normalized_text.split()
        )

        db.commit()

def test_changed_source_invalidates_profile(
    profile_client,
):
    client, engine, resume_id, calls = profile_client

    endpoint = f"/api/v1/resumes/{resume_id}"

    first = client.post(f"{endpoint}/parse")

    assert first.status_code == 200

    change_extraction_text(
        engine,
        resume_id,
    )

    stale = client.get(f"{endpoint}/profile")

    assert stale.status_code == 409

    assert stale.json()["detail"]["code"] == (
        "stale_profile"
    )

    assert len(calls) == 1

    refreshed = client.post(
        f"{endpoint}/parse"
    )

    assert refreshed.status_code == 200

    assert len(calls) == 2

    assert refreshed.json()["id"] == first.json()["id"]


def test_prompt_version_invalidates_profile(
    profile_client,
    monkeypatch,
):
    client, _, resume_id, calls = profile_client

    endpoint = f"/api/v1/resumes/{resume_id}"

    first = client.post(f"{endpoint}/parse")

    assert first.status_code == 200

    monkeypatch.setattr(
        resume_profile,
        "RESUME_PROMPT_VERSION",
        "2.0",
    )

    stale = client.get(f"{endpoint}/profile")

    assert stale.status_code == 409

    refreshed = client.post(
        f"{endpoint}/parse"
    )

    assert refreshed.status_code == 200

    assert refreshed.json()["prompt_version"] == "2.0"

    assert len(calls) == 2

def test_failed_profile_refresh_preserves_data(
    profile_client,
    monkeypatch,
):
    client, _, resume_id, _ = profile_client

    endpoint = f"/api/v1/resumes/{resume_id}"

    first = client.post(f"{endpoint}/parse")

    assert first.status_code == 200

    def failing_parse(*args, **kwargs):
        raise OllamaError(
            "ollama_timeout",
            "Local model inference timed out.",
        )

    monkeypatch.setattr(
        resume_profile,
        "parse_and_verify_resume",
        failing_parse,
    )

    failed = client.post(
        f"{endpoint}/parse",
        params={"force": True},
    )

    assert failed.status_code == 504

    retrieved = client.get(f"{endpoint}/profile")

    assert retrieved.status_code == 200

    assert retrieved.json() == first.json()

def test_resume_deletion_removes_profile(
    profile_client,
):
    client, engine, resume_id, _ = profile_client

    endpoint = f"/api/v1/resumes/{resume_id}"

    parsed = client.post(f"{endpoint}/parse")

    assert parsed.status_code == 200

    deleted = client.delete(endpoint)

    assert deleted.status_code == 204

    with Session(engine) as db:

        for model in (
            ResumeDocument,
            ResumeExtraction,
            ResumeProfileRecord,
        ):
            count = db.scalar(
                select(func.count()).select_from(
                    model
                )
            )

            assert count == 0

    response = client.get(f"{endpoint}/profile")

    assert response.status_code == 404

def test_low_quality_extraction_blocks_matching(
    profile_client,
):
    client, engine, resume_id, _ = profile_client

    with Session(engine) as db:
        extraction = db.scalar(
            select(ResumeExtraction).where(
                ResumeExtraction.resume_id == resume_id
            )
        )

        extraction.quality_status = "review_required"

        extraction.quality_warnings = [
            "pages_without_text"
        ]

        db.commit()

    response = client.post(
        f"/api/v1/resumes/{resume_id}/parse"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["verification_status"] == (
        "review_required"
    )

    assert data["eligible_for_matching"] is False

    assert any(
        issue["code"] == "extraction_review_required"
        for issue in data["verification_json"]["issues"]
    )

def test_source_changes_during_parsing(
    profile_client,
    monkeypatch,
):
    client, engine, resume_id, _ = profile_client

    original_parse = (
        resume_profile.parse_and_verify_resume
    )

    def concurrent_change(text, client=None):
        result = original_parse(
            text,
            client=client,
        )

        change_extraction_text(
            engine,
            resume_id,
        )

        return result

    monkeypatch.setattr(
        resume_profile,
        "parse_and_verify_resume",
        concurrent_change,
    )

    response = client.post(
        f"/api/v1/resumes/{resume_id}/parse"
    )

    assert response.status_code == 409

    assert response.json()["detail"]["code"] == (
        "source_changed"
    )

    with Session(engine) as db:
        count = db.scalar(
            select(func.count()).select_from(
                ResumeProfileRecord
            )
        )

        assert count == 0

def test_outdated_extraction_requires_refresh(
    profile_client,
):
    client, engine, resume_id, calls = profile_client

    with Session(engine) as db:
        extraction = db.scalar(
            select(ResumeExtraction).where(
                ResumeExtraction.resume_id == resume_id
            )
        )

        extraction.pipeline_version = "outdated"

        db.commit()

    response = client.post(
        f"/api/v1/resumes/{resume_id}/parse"
    )

    assert response.status_code == 409

    assert response.json()["detail"]["code"] == (
        "stale_extraction"
    )

    assert calls == []

