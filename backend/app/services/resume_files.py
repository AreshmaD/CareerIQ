import hashlib
import io
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
from zipfile import BadZipFile, ZipFile


MAX_FILE_SIZE = 10 * 1024 * 1024

MAX_DOCX_EXPANDED_SIZE = 50 * 1024 * 1024

MAX_DOCX_ENTRIES = 1000


SUPPORTED_TYPES = {
    ".pdf": "application/pdf",
    ".docx": (
        "application/vnd.openxmlformats-officedocument"
        ".wordprocessingml.document"
    ),
}


class ResumeValidationError(ValueError):
    """Raised when a resume file fails validation."""


@dataclass(frozen=True)
class ValidatedResume:
    original_filename: str
    extension: str
    content_type: str
    size_bytes: int
    sha256: str
    content: bytes


def validate_filename(filename: str) -> str:
    if not filename or not filename.strip():
        raise ResumeValidationError(
            "A filename is required."
        )

    filename = filename.strip()

    if len(filename) > 255:
        raise ResumeValidationError(
            "Filename is too long."
        )

    if (
        "/" in filename
        or "\\" in filename
        or any(ord(char) < 32 for char in filename)
    ):
        raise ResumeValidationError(
            "Invalid filename."
        )

    return filename


def validate_pdf(content: bytes) -> None:
    if not content.startswith(b"%PDF-"):
        raise ResumeValidationError(
            "Invalid PDF file."
        )


def validate_docx(content: bytes) -> None:
    try:
        with ZipFile(io.BytesIO(content)) as archive:
            entries = archive.infolist()

            if len(entries) > MAX_DOCX_ENTRIES:
                raise ResumeValidationError(
                    "DOCX contains too many entries."
                )

            expanded_size = sum(
                entry.file_size
                for entry in entries
            )

            if expanded_size > MAX_DOCX_EXPANDED_SIZE:
                raise ResumeValidationError(
                    "DOCX expanded size exceeds the limit."
                )

            if any(
                entry.flag_bits & 1
                for entry in entries
            ):
                raise ResumeValidationError(
                    "Encrypted DOCX files are not supported."
                )

            names = {
                entry.filename
                for entry in entries
                if not entry.is_dir()
            }

            required_files = {
                "[Content_Types].xml",
                "word/document.xml",
            }

            if not required_files.issubset(names):
                raise ResumeValidationError(
                    "Invalid DOCX document structure."
                )

    except BadZipFile as exc:
        raise ResumeValidationError(
            "Invalid DOCX file."
        ) from exc


def validate_resume_upload(
    filename: str,
    stream: BinaryIO,
) -> ValidatedResume:

    filename = validate_filename(filename)

    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_TYPES:
        raise ResumeValidationError(
            "Only PDF and DOCX files are supported."
        )

    content = stream.read(MAX_FILE_SIZE + 1)

    if not content:
        raise ResumeValidationError(
            "The uploaded file is empty."
        )

    if len(content) > MAX_FILE_SIZE:
        raise ResumeValidationError(
            "File size exceeds the 10 MB limit."
        )

    if extension == ".pdf":
        validate_pdf(content)

    elif extension == ".docx":
        validate_docx(content)

    file_hash = hashlib.sha256(
        content
    ).hexdigest()

    return ValidatedResume(
        original_filename=filename,
        extension=extension,
        content_type=SUPPORTED_TYPES[extension],
        size_bytes=len(content),
        sha256=file_hash,
        content=content,
    )