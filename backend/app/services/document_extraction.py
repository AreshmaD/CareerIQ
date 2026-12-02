import io

from dataclasses import dataclass

from pypdf import PdfReader

from app.services.resume_files import MAX_FILE_SIZE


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