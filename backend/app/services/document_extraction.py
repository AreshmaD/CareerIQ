import io

from dataclasses import dataclass

from pypdf import PdfReader

from app.services.resume_files import MAX_FILE_SIZE

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.services.resume_files import (
    ResumeValidationError,
    validate_docx,
)

MAX_DOCX_TABLE_DEPTH = 10

MAX_DOCX_BLOCKS = 10_000

MAX_PDF_PAGES = 50

MAX_EXTRACTED_CHARACTERS = 200_000

MAX_PAGE_STREAM_BYTES = 10 * 1024 * 1024


class DocumentExtractionError(ValueError):
    """Raised when document extraction fails."""

    def __init__(self, code: str, message: str):
        self.code = code

        super().__init__(message)


@dataclass(frozen=True)
class ExtractionResult:
    text: str
    source_format: str
    extraction_method: str
    page_count: int | None
    pages_with_text: int | None
    character_count: int


def extract_pdf_text(
    content: bytes,
) -> ExtractionResult:

    if not content:
        raise DocumentExtractionError(
            "empty_document",
            "The PDF document is empty.",
        )

    if len(content) > MAX_FILE_SIZE:
        raise DocumentExtractionError(
            "file_too_large",
            "The PDF exceeds the file size limit.",
        )

    try:
        reader = PdfReader(
            io.BytesIO(content),
            strict=False,
        )

        if reader.is_encrypted:
            raise DocumentExtractionError(
                "encrypted_pdf",
                "Encrypted PDFs are not supported.",
            )

        page_count = len(reader.pages)

        if page_count > MAX_PDF_PAGES:
            raise DocumentExtractionError(
                "page_limit_exceeded",
                f"PDF exceeds the {MAX_PDF_PAGES}-page limit.",
            )

        extracted_pages = []

        pages_with_text = 0

        character_count = 0

        for page in reader.pages:

            # Check the decoded page stream size.
            stream = page.get_contents()

            if (
                stream is not None
                and len(stream.get_data())
                > MAX_PAGE_STREAM_BYTES
            ):
                raise DocumentExtractionError(
                    "page_stream_too_large",
                    "PDF page content exceeds the processing limit.",
                )

            page_text = (
                page.extract_text() or ""
            ).strip()

            if page_text:
                pages_with_text += 1

            character_count += len(page_text)

            if extracted_pages:
                character_count += 2

            if character_count > MAX_EXTRACTED_CHARACTERS:
                raise DocumentExtractionError(
                    "text_limit_exceeded",
                    "Extracted text exceeds the character limit.",
                )

            extracted_pages.append(page_text)

        text = "\n\n".join(
            extracted_pages
        ).strip()

        if not text:
            raise DocumentExtractionError(
                "no_extractable_text",
                "No extractable text was found. "
                "The document may require OCR.",
            )

        return ExtractionResult(
            text=text,
            source_format="pdf",
            extraction_method="pypdf",
            page_count=page_count,
            pages_with_text=pages_with_text,
            character_count=len(text),
        )

    except DocumentExtractionError:
        raise

    except Exception as exc:
        raise DocumentExtractionError(
            "pdf_extraction_failed",
            "Unable to extract text from the PDF.",
        ) from exc

def _iter_docx_text(container, depth=0):
    """
    Extract paragraphs and table content
    in their original document order.
    """

    for block in container.iter_inner_content():

        if isinstance(block, Paragraph):
            yield block.text.strip()

        elif isinstance(block, Table):

            if depth >= MAX_DOCX_TABLE_DEPTH:
                raise DocumentExtractionError(
                    "table_depth_exceeded",
                    "DOCX table nesting exceeds the limit.",
                )

            seen_cells = set()

            for row in block.rows:
                for cell in row.cells:

                    # Merged cells can appear more than once.
                    # Keep each underlying XML cell only once.

                    if cell._tc in seen_cells:
                        continue

                    seen_cells.add(cell._tc)

                    yield from _iter_docx_text(
                        cell,
                        depth=depth + 1,
                    )


def extract_docx_text(
    content: bytes,
) -> ExtractionResult:

    if not content:
        raise DocumentExtractionError(
            "empty_document",
            "The DOCX document is empty.",
        )

    if len(content) > MAX_FILE_SIZE:
        raise DocumentExtractionError(
            "file_too_large",
            "The DOCX exceeds the file size limit.",
        )

    try:
        # Reuse our existing DOCX archive validation.

        validate_docx(content)

        document = Document(
            io.BytesIO(content)
        )

        text_blocks = []

        character_count = 0

        for index, block in enumerate(
            _iter_docx_text(document),
            start=1,
        ):

            if index > MAX_DOCX_BLOCKS:
                raise DocumentExtractionError(
                    "block_limit_exceeded",
                    "DOCX exceeds the text block limit.",
                )

            if not block:
                continue

            character_count += len(block)

            if text_blocks:
                character_count += 1

            if character_count > MAX_EXTRACTED_CHARACTERS:
                raise DocumentExtractionError(
                    "text_limit_exceeded",
                    "Extracted text exceeds the character limit.",
                )

            text_blocks.append(block)

        text = "\n".join(text_blocks).strip()

        if not text:
            raise DocumentExtractionError(
                "no_extractable_text",
                "No extractable text was found in the DOCX.",
            )

        return ExtractionResult(
            text=text,
            source_format="docx",
            extraction_method="python-docx",
            page_count=None,
            pages_with_text=None,
            character_count=len(text),
        )

    except DocumentExtractionError:
        raise

    except ResumeValidationError as exc:
        raise DocumentExtractionError(
            "invalid_docx",
            "The DOCX document is invalid.",
        ) from exc

    except Exception as exc:
        raise DocumentExtractionError(
            "docx_extraction_failed",
            "Unable to extract text from the DOCX.",
        ) from exc

def extract_document_text(
    content: bytes,
    extension: str,
) -> ExtractionResult:

    extension = extension.lower()

    if extension == ".pdf":
        return extract_pdf_text(content)

    if extension == ".docx":
        return extract_docx_text(content)

    raise DocumentExtractionError(
        "unsupported_format",
        "Only PDF and DOCX documents are supported.",
    )
