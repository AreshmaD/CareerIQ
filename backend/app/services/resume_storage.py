import hashlib
import os
import re
import stat

from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import ResumeDocument
from app.resume_schemas import ResumeCreate

from app.services.resume_files import (
    MAX_FILE_SIZE,
    ValidatedResume,
)


STORAGE_KEY_PATTERN = re.compile(
    r"[0-9a-f]{32}\.(pdf|docx)"
)


class ResumeStorageError(RuntimeError):
    """Raised when a stored document cannot be accessed safely."""


class DuplicateResumeError(ValueError):
    """Raised when an identical resume already exists."""

    def __init__(self, existing_id: int):
        self.existing_id = existing_id

        super().__init__(
            "An identical resume already exists."
        )


def get_resume_storage_dir(
    database_path: str | Path,
) -> Path:
    return Path(database_path).parent / "resumes"


def _prepare_storage_dir(
    storage_dir: Path,
) -> None:
    if storage_dir.is_symlink():
        raise ResumeStorageError(
            "Storage directory cannot be a symbolic link."
        )

    storage_dir.mkdir(
        parents=True,
        exist_ok=True,
        mode=0o700,
    )

    storage_dir.chmod(0o700)


def _storage_path(
    storage_dir: Path,
    storage_key: str,
) -> Path:
    if not STORAGE_KEY_PATTERN.fullmatch(
        storage_key
    ):
        raise ResumeStorageError(
            "Invalid storage key."
        )

    if storage_dir.is_symlink():
        raise ResumeStorageError(
            "Invalid storage directory."
        )

    return storage_dir / storage_key


def _write_file(
    path: Path,
    content: bytes,
) -> None:
    # Exclusive creation prevents overwriting
    # any existing document.

    flags = (
        os.O_WRONLY
        | os.O_CREAT
        | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0)
    )

    fd = os.open(
        path,
        flags,
        0o600,
    )

    try:
        with os.fdopen(fd, "wb") as output:
            output.write(content)
            output.flush()

            os.fsync(output.fileno())

    except Exception:
        path.unlink(missing_ok=True)
        raise


def store_resume(
    db: Session,
    validated: ValidatedResume,
    storage_dir: Path,
) -> ResumeDocument:
    """
    Store a validated resume and its metadata.

    This service owns the transaction. Use a
    dedicated session without unrelated writes.
    """

    storage_key = (
        uuid4().hex + validated.extension
    )

    metadata = ResumeCreate(
        original_filename=validated.original_filename,
        storage_key=storage_key,
        extension=validated.extension,
        content_type=validated.content_type,
        size_bytes=validated.size_bytes,
        sha256=validated.sha256,
    )

    document = ResumeDocument(
        **metadata.model_dump()
    )

    storage_dir = Path(storage_dir)

    path = _storage_path(
        storage_dir,
        storage_key,
    )

    file_created = False

    try:
        db.add(document)

        # Check database constraints before
        # writing the physical document.
        db.flush()

        _prepare_storage_dir(storage_dir)

        _write_file(
            path,
            validated.content,
        )

        file_created = True

        db.commit()

    except IntegrityError as exc:
        db.rollback()

        if file_created:
            path.unlink(missing_ok=True)

        existing = db.scalar(
            select(ResumeDocument).where(
                ResumeDocument.sha256
                == validated.sha256
            )
        )

        if existing is not None:
            raise DuplicateResumeError(
                existing.id
            ) from exc

        raise

    except Exception:
        db.rollback()

        if file_created:
            path.unlink(missing_ok=True)

        raise

    db.refresh(document)

    return document


def read_resume_file(
    document: ResumeDocument,
    storage_dir: Path,
) -> bytes:
    """
    Read a stored resume and verify its integrity.
    """

    path = _storage_path(
        Path(storage_dir),
        document.storage_key,
    )

    if path.suffix != document.extension:
        raise ResumeStorageError(
            "Stored document type does not match."
        )

    if path.is_symlink():
        raise ResumeStorageError(
            "Symbolic links are not supported."
        )

    try:
        flags = (
            os.O_RDONLY
            | getattr(os, "O_NOFOLLOW", 0)
            | getattr(os, "O_NONBLOCK", 0)
        )

        fd = os.open(path, flags)

        with os.fdopen(fd, "rb") as source:
            if not stat.S_ISREG(
                os.fstat(source.fileno()).st_mode
            ):
                raise ResumeStorageError(
                    "Stored document is not a regular file."
                )

            content = source.read(
                MAX_FILE_SIZE + 1
            )

    except OSError as exc:
        raise ResumeStorageError(
            "Unable to read stored resume."
        ) from exc

    if (
        len(content) > MAX_FILE_SIZE
        or len(content) != document.size_bytes
    ):
        raise ResumeStorageError(
            "Stored resume size does not match."
        )

    actual_hash = hashlib.sha256(
        content
    ).hexdigest()

    if actual_hash != document.sha256:
        raise ResumeStorageError(
            "Stored resume failed integrity verification."
        )

    return content

class ResumeNotFoundError(LookupError):
    """Raised when a resume record no longer exists."""


class ResumeCleanupError(ResumeStorageError):
    """Metadata deleted, but physical file cleanup failed."""


def delete_resume(
    db: Session,
    document: ResumeDocument,
    storage_dir: Path,
) -> None:
    """
    Delete resume metadata and its physical file.

    This service owns the database transaction.
    Use a dedicated request session.
    """

    document_id = document.id
    storage_key = document.storage_key

    path = _storage_path(
        Path(storage_dir),
        storage_key,
    )

    if path.suffix != document.extension:
        raise ResumeStorageError(
            "Stored document type does not match."
        )

    temporary_path = path.with_name(
        f".deleting-{uuid4().hex}-{storage_key}"
    )

    file_moved = False

    try:
        # Delete only the expected database record.
        # The operation remains uncommitted.

        result = db.execute(
            ResumeDocument.__table__.delete().where(
                ResumeDocument.id == document_id,
                ResumeDocument.storage_key == storage_key,
            )
        )

        if result.rowcount != 1:
            raise ResumeNotFoundError(
                "Resume not found."
            )

        # Inspect the file without following symlinks.

        try:
            file_stat = path.lstat()
        except FileNotFoundError:
            file_stat = None

        if file_stat is not None:
            if not stat.S_ISREG(file_stat.st_mode):
                raise ResumeStorageError(
                    "Stored resume is not a regular file."
                )

            # Keep the file recoverable until commit.

            path.rename(temporary_path)
            file_moved = True

        db.commit()

    except Exception:
        try:
            if file_moved:
                temporary_path.rename(path)
        finally:
            db.rollback()

        raise

    # The database deletion has been committed.
    # Now permanently remove the temporary file.

    if file_moved:
        try:
            temporary_path.unlink()
        except OSError as exc:
            raise ResumeCleanupError(
                "Resume metadata deleted, "
                "but file cleanup failed."
            ) from exc