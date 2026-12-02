import io
import stat

from types import SimpleNamespace

import pytest

from sqlalchemy import (
    create_engine,
    func,
    select,
)

from sqlalchemy.orm import Session

from app.models import ResumeDocument

from app.services import resume_storage

from app.services.resume_files import (
    validate_resume_upload,
)

from app.services.resume_storage import (
    DuplicateResumeError,
    ResumeStorageError,
    get_resume_storage_dir,
    read_resume_file,
    store_resume,
)


@pytest.fixture
def resume_db():
    engine = create_engine(
        "sqlite:///:memory:"
    )

    ResumeDocument.__table__.create(engine)

    try:
        with Session(engine) as session:
            yield session

    finally:
        engine.dispose()


@pytest.fixture
def storage_dir(tmp_path):
    return tmp_path / "resumes"


def make_resume(
    filename="resume.pdf",
    content=b"%PDF-1.7\nSample resume",
):
    return validate_resume_upload(
        filename,
        io.BytesIO(content),
    )


def count_documents(db):
    return db.scalar(
        select(func.count()).select_from(
            ResumeDocument
        )
    )


def test_store_and_read_resume(
    resume_db,
    storage_dir,
):
    validated = make_resume()

    document = store_resume(
        resume_db,
        validated,
        storage_dir,
    )

    path = storage_dir / document.storage_key

    assert document.id is not None
    assert path.is_file()

    assert document.original_filename == "resume.pdf"

    assert document.storage_key != "resume.pdf"

    assert document.sha256 == validated.sha256

    assert count_documents(resume_db) == 1

    assert read_resume_file(
        document,
        storage_dir,
    ) == validated.content

    assert stat.S_IMODE(
        path.stat().st_mode
    ) == 0o600

    assert stat.S_IMODE(
        storage_dir.stat().st_mode
    ) == 0o700


def test_duplicate_resume_is_rejected(
    resume_db,
    storage_dir,
):
    first = store_resume(
        resume_db,
        make_resume(),
        storage_dir,
    )

    with pytest.raises(
        DuplicateResumeError
    ) as error:

        store_resume(
            resume_db,
            make_resume("resume_copy.pdf"),
            storage_dir,
        )

    assert error.value.existing_id == first.id

    assert count_documents(resume_db) == 1

    assert len(list(storage_dir.iterdir())) == 1


def test_different_resumes_are_stored(
    resume_db,
    storage_dir,
):
    first = store_resume(
        resume_db,
        make_resume(),
        storage_dir,
    )

    second = store_resume(
        resume_db,
        make_resume(
            content=b"%PDF-1.7\nUpdated resume"
        ),
        storage_dir,
    )

    assert first.id != second.id

    assert first.sha256 != second.sha256

    assert first.storage_key != second.storage_key

    assert count_documents(resume_db) == 2

    assert len(list(storage_dir.iterdir())) == 2


@pytest.mark.parametrize(
    "storage_key",
    [
        "../resume.pdf",
        "/tmp/resume.pdf",
        "resume.pdf",
    ],
)
def test_invalid_storage_key_is_rejected(
    resume_db,
    storage_dir,
    storage_key,
):
    document = store_resume(
        resume_db,
        make_resume(),
        storage_dir,
    )

    document.storage_key = storage_key

    with pytest.raises(
        ResumeStorageError,
        match="Invalid storage key",
    ):
        read_resume_file(
            document,
            storage_dir,
        )


def test_missing_file_is_detected(
    resume_db,
    storage_dir,
):
    document = store_resume(
        resume_db,
        make_resume(),
        storage_dir,
    )

    path = storage_dir / document.storage_key

    path.unlink()

    with pytest.raises(
        ResumeStorageError,
        match="Unable to read",
    ):
        read_resume_file(
            document,
            storage_dir,
        )


def test_modified_file_is_detected(
    resume_db,
    storage_dir,
):
    validated = make_resume()

    document = store_resume(
        resume_db,
        validated,
        storage_dir,
    )

    path = storage_dir / document.storage_key

    # Modify content without changing file size.
    path.write_bytes(
        validated.content[:-1] + b"!"
    )

    with pytest.raises(
        ResumeStorageError,
        match="integrity verification",
    ):
        read_resume_file(
            document,
            storage_dir,
        )


def test_file_write_failure_rolls_back_database(
    resume_db,
    storage_dir,
    monkeypatch,
):
    def failing_write(*args, **kwargs):
        raise OSError(
            "Simulated disk write failure"
        )

    monkeypatch.setattr(
        resume_storage,
        "_write_file",
        failing_write,
    )

    with pytest.raises(
        OSError,
        match="Simulated disk write failure",
    ):
        store_resume(
            resume_db,
            make_resume(),
            storage_dir,
        )

    assert count_documents(resume_db) == 0

    assert list(storage_dir.iterdir()) == []


def test_commit_failure_removes_stored_file(
    resume_db,
    storage_dir,
    monkeypatch,
):
    def failing_commit():
        raise RuntimeError(
            "Simulated commit failure"
        )

    monkeypatch.setattr(
        resume_db,
        "commit",
        failing_commit,
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated commit failure",
    ):
        store_resume(
            resume_db,
            make_resume(),
            storage_dir,
        )

    assert count_documents(resume_db) == 0

    assert list(storage_dir.iterdir()) == []


def test_existing_file_is_not_overwritten(
    resume_db,
    storage_dir,
    monkeypatch,
):
    storage_dir.mkdir()

    fixed_uuid = "a" * 32

    existing_file = (
        storage_dir / f"{fixed_uuid}.pdf"
    )

    existing_content = b"Existing document"

    existing_file.write_bytes(
        existing_content
    )

    monkeypatch.setattr(
        resume_storage,
        "uuid4",
        lambda: SimpleNamespace(
            hex=fixed_uuid
        ),
    )

    with pytest.raises(FileExistsError):
        store_resume(
            resume_db,
            make_resume(),
            storage_dir,
        )

    assert existing_file.read_bytes() == (
        existing_content
    )

    assert count_documents(resume_db) == 0


def test_storage_directories_are_isolated(
    tmp_path,
):
    demo_database = (
        tmp_path / "demo" / "careeriq_demo.db"
    )

    private_database = (
        tmp_path / "private" / "careeriq.db"
    )

    demo_storage = get_resume_storage_dir(
        demo_database
    )

    private_storage = get_resume_storage_dir(
        private_database
    )

    assert demo_storage == (
        tmp_path / "demo" / "resumes"
    )

    assert private_storage == (
        tmp_path / "private" / "resumes"
    )

    assert demo_storage != private_storage

def test_failed_deletion_restores_file(
    resume_db,
    storage_dir,
    monkeypatch,
):
    validated = make_resume()

    document = store_resume(
        resume_db,
        validated,
        storage_dir,
    )

    document_id = document.id
    path = storage_dir / document.storage_key

    def failing_commit():
        raise RuntimeError(
            "Simulated deletion commit failure"
        )

    monkeypatch.setattr(
        resume_db,
        "commit",
        failing_commit,
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated deletion commit failure",
    ):
        resume_storage.delete_resume(
            resume_db,
            document,
            storage_dir,
        )

    assert path.exists()
    assert path.read_bytes() == validated.content

    assert resume_db.get(
        ResumeDocument,
        document_id,
    ) is not None

    assert count_documents(resume_db) == 1
    assert len(list(storage_dir.iterdir())) == 1

def test_resume_storage_environment_isolation(
    tmp_path,
):
    validated = make_resume()

    environments = {
        "demo": "careeriq_demo.db",
        "private": "careeriq.db",
    }

    stored_paths = {}

    for environment, database_name in environments.items():
        database_path = (
            tmp_path
            / environment
            / database_name
        )

        database_path.parent.mkdir()

        engine = create_engine(
            f"sqlite:///{database_path}"
        )

        try:
            ResumeDocument.__table__.create(
                engine
            )

            storage_dir = get_resume_storage_dir(
                database_path
            )

            with Session(engine) as db:
                document = store_resume(
                    db,
                    validated,
                    storage_dir,
                )

                stored_paths[environment] = (
                    storage_dir
                    / document.storage_key
                )

                assert count_documents(db) == 1

                assert document.sha256 == (
                    validated.sha256
                )

                assert read_resume_file(
                    document,
                    storage_dir,
                ) == validated.content

        finally:
            engine.dispose()

    assert (
        stored_paths["demo"].parent
        != stored_paths["private"].parent
    )

    assert stored_paths["demo"].exists()
    assert stored_paths["private"].exists()