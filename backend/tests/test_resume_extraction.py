import io

import pytest

from docx import Document

from sqlalchemy import (
    create_engine,
    event,
    select,
    func,
)

from sqlalchemy.orm import Session

from app.models import (
    ResumeDocument,
    ResumeExtraction,
)

from app.services import resume_extraction

from app.services.document_extraction import (
    DocumentExtractionError,
)

from app.services.resume_files import (
    validate_resume_upload,
)

from app.services.resume_storage import (
    ResumeNotFoundError,
    store_resume,
    delete_resume,
)

from app.services.resume_extraction import (
    extract_and_save_resume,
    get_resume_extraction,
)


@pytest.fixture
def resume_db(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}"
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

    try:
        with Session(engine) as session:
            yield session

    finally:
        engine.dispose()


@pytest.fixture
def storage_dir(tmp_path):
    return tmp_path / "resumes"


@pytest.fixture
def stored_resume(
    resume_db,
    storage_dir,
):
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

    buffer.seek(0)

    validated = validate_resume_upload(
        "sample_resume.docx",
        buffer,
    )

    return store_resume(
        resume_db,
        validated,
        storage_dir,
    )


def count_extractions(db):
    return db.scalar(
        select(func.count()).select_from(
            ResumeExtraction
        )
    )

def test_extract_and_save_resume(
    resume_db,
    storage_dir,
    stored_resume,
):
    result = extract_and_save_resume(
        resume_db,
        stored_resume.id,
        storage_dir,
    )

    assert result.id is not None

    assert result.resume_id == stored_resume.id

    assert "Jordan Example" in result.raw_text

    assert "Python SQL" in (
        result.normalized_text
    )

    assert result.source_format == "docx"

    assert result.extraction_method == (
        "python-docx"
    )

    assert result.source_sha256 == (
        stored_resume.sha256
    )

    assert result.quality_status == "ok"

    assert result.quality_warnings == []

    assert result.character_count == len(
        result.normalized_text
    )

    assert result.page_count is None

    assert count_extractions(resume_db) == 1

    # Verify persistence using a separate session.

    with Session(resume_db.get_bind()) as reader:
        saved = get_resume_extraction(
            reader,
            stored_resume.id,
        )

        assert saved is not None

        assert saved.normalized_text == (
            result.normalized_text
        )

def test_existing_extraction_is_reused(
    resume_db,
    storage_dir,
    stored_resume,
    monkeypatch,
):
    first = extract_and_save_resume(
        resume_db,
        stored_resume.id,
        storage_dir,
    )

    first_id = first.id

    first_timestamp = first.extracted_at

    def unexpected_extraction(*args, **kwargs):
        pytest.fail(
            "Cached extraction should be reused."
        )

    monkeypatch.setattr(
        resume_extraction,
        "prepare_document",
        unexpected_extraction,
    )

    second = extract_and_save_resume(
        resume_db,
        stored_resume.id,
        storage_dir,
    )

    assert second.id == first_id

    assert second.extracted_at == first_timestamp

    assert count_extractions(resume_db) == 1

def test_force_reextraction(
    resume_db,
    storage_dir,
    stored_resume,
    monkeypatch,
):
    first = extract_and_save_resume(
        resume_db,
        stored_resume.id,
        storage_dir,
    )

    first_id = first.id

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

    second = extract_and_save_resume(
        resume_db,
        stored_resume.id,
        storage_dir,
        force=True,
    )

    assert len(calls) == 1

    assert second.id == first_id

    assert count_extractions(resume_db) == 1

def test_pipeline_version_refreshes_extraction(
    resume_db,
    storage_dir,
    stored_resume,
    monkeypatch,
):
    first = extract_and_save_resume(
        resume_db,
        stored_resume.id,
        storage_dir,
    )

    first_id = first.id

    assert first.pipeline_version == "1.0"

    monkeypatch.setattr(
        resume_extraction,
        "EXTRACTION_PIPELINE_VERSION",
        "2.0",
    )

    second = extract_and_save_resume(
        resume_db,
        stored_resume.id,
        storage_dir,
    )

    assert second.id == first_id

    assert second.pipeline_version == "2.0"

    assert count_extractions(resume_db) == 1

def test_failed_refresh_preserves_extraction(
    resume_db,
    storage_dir,
    stored_resume,
    monkeypatch,
):
    resume_id = stored_resume.id

    first = extract_and_save_resume(
        resume_db,
        resume_id,
        storage_dir,
    )

    original_text = first.normalized_text

    original_timestamp = first.extracted_at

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

    with pytest.raises(
        DocumentExtractionError
    ):
        extract_and_save_resume(
            resume_db,
            resume_id,
            storage_dir,
            force=True,
        )

    saved = get_resume_extraction(
        resume_db,
        resume_id,
    )

    assert saved is not None

    assert saved.normalized_text == (
        original_text
    )

    assert saved.extracted_at == (
        original_timestamp
    )

    assert count_extractions(resume_db) == 1

def test_failed_initial_extraction(
    resume_db,
    storage_dir,
):
    validated = validate_resume_upload(
        "invalid.pdf",
        io.BytesIO(
            b"%PDF-1.7\nInvalid PDF document"
        ),
    )

    document = store_resume(
        resume_db,
        validated,
        storage_dir,
    )

    resume_id = document.id

    with pytest.raises(
        DocumentExtractionError
    ):
        extract_and_save_resume(
            resume_db,
            resume_id,
            storage_dir,
        )

    assert get_resume_extraction(
        resume_db,
        resume_id,
    ) is None

    assert resume_db.get(
        ResumeDocument,
        resume_id,
    ) is not None

    assert count_extractions(resume_db) == 0

def test_extract_missing_resume(
    resume_db,
    storage_dir,
):
    with pytest.raises(
        ResumeNotFoundError
    ):
        extract_and_save_resume(
            resume_db,
            999999,
            storage_dir,
        )

    assert count_extractions(resume_db) == 0

def test_delete_resume_removes_extraction(
    resume_db,
    storage_dir,
    stored_resume,
):
    resume_id = stored_resume.id

    path = (
        storage_dir
        / stored_resume.storage_key
    )

    extract_and_save_resume(
        resume_db,
        resume_id,
        storage_dir,
    )

    assert count_extractions(resume_db) == 1

    delete_resume(
        resume_db,
        stored_resume,
        storage_dir,
    )

    with Session(resume_db.get_bind()) as reader:
        assert reader.get(
            ResumeDocument,
            resume_id,
        ) is None

        assert get_resume_extraction(
            reader,
            resume_id,
        ) is None

        assert count_extractions(reader) == 0

    assert not path.exists()

def test_extraction_commit_failure(
    resume_db,
    storage_dir,
    stored_resume,
    monkeypatch,
):
    resume_id = stored_resume.id

    def failing_commit():
        raise RuntimeError(
            "Simulated commit failure."
        )

    with monkeypatch.context() as patch:
        patch.setattr(
            resume_db,
            "commit",
            failing_commit,
        )

        with pytest.raises(
            RuntimeError,
            match="Simulated commit failure",
        ):
            extract_and_save_resume(
                resume_db,
                resume_id,
                storage_dir,
            )

    assert count_extractions(resume_db) == 0

    assert resume_db.get(
        ResumeDocument,
        resume_id,
    ) is not None

