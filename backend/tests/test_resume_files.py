import hashlib
import io
from zipfile import ZipFile

import pytest

from app.services.resume_files import (
    MAX_FILE_SIZE,
    ResumeValidationError,
    validate_resume_upload,
)


def make_docx(include_document=True):
    buffer = io.BytesIO()

    with ZipFile(buffer, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            "<Types/>",
        )

        if include_document:
            archive.writestr(
                "word/document.xml",
                "<document>Sample resume</document>",
            )

    return buffer.getvalue()


def test_valid_pdf():
    content = b"%PDF-1.7\nSample resume"

    result = validate_resume_upload(
        "resume.pdf",
        io.BytesIO(content),
    )

    assert result.original_filename == "resume.pdf"
    assert result.extension == ".pdf"
    assert result.content_type == "application/pdf"
    assert result.size_bytes == len(content)
    assert result.content == content

    assert result.sha256 == hashlib.sha256(
        content
    ).hexdigest()


def test_valid_docx():
    content = make_docx()

    result = validate_resume_upload(
        "resume.docx",
        io.BytesIO(content),
    )

    assert result.extension == ".docx"
    assert result.size_bytes == len(content)


def test_empty_file():
    with pytest.raises(
        ResumeValidationError,
        match="empty",
    ):
        validate_resume_upload(
            "resume.pdf",
            io.BytesIO(b""),
        )


def test_unsupported_file_type():
    with pytest.raises(
        ResumeValidationError,
        match="Only PDF and DOCX",
    ):
        validate_resume_upload(
            "resume.exe",
            io.BytesIO(b"sample"),
        )


@pytest.mark.parametrize(
    "filename",
    [
        "../resume.pdf",
        "folder/resume.pdf",
        "folder\\resume.pdf",
    ],
)
def test_invalid_filename(filename):
    with pytest.raises(
        ResumeValidationError,
        match="Invalid filename",
    ):
        validate_resume_upload(
            filename,
            io.BytesIO(b"%PDF-1.7"),
        )


def test_oversized_file():
    content = b"%PDF-1.7" + (
        b"x" * MAX_FILE_SIZE
    )

    with pytest.raises(
        ResumeValidationError,
        match="size exceeds",
    ):
        validate_resume_upload(
            "resume.pdf",
            io.BytesIO(content),
        )


def test_invalid_pdf_content():
    with pytest.raises(
        ResumeValidationError,
        match="Invalid PDF",
    ):
        validate_resume_upload(
            "resume.pdf",
            io.BytesIO(b"Not a PDF"),
        )


def test_invalid_docx_content():
    with pytest.raises(
        ResumeValidationError,
        match="Invalid DOCX",
    ):
        validate_resume_upload(
            "resume.docx",
            io.BytesIO(b"Not a DOCX"),
        )


def test_missing_docx_document():
    content = make_docx(
        include_document=False
    )

    with pytest.raises(
        ResumeValidationError,
        match="Invalid DOCX document structure",
    ):
        validate_resume_upload(
            "resume.docx",
            io.BytesIO(content),
        )


def test_duplicate_content_has_same_hash():
    content = b"%PDF-1.7\nSample resume"

    first = validate_resume_upload(
        "resume.pdf",
        io.BytesIO(content),
    )

    second = validate_resume_upload(
        "resume_copy.pdf",
        io.BytesIO(content),
    )

    assert first.sha256 == second.sha256