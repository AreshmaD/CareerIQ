import re
import unicodedata

from dataclasses import dataclass
from typing import Literal

from app.services.document_extraction import (
    DocumentExtractionError,
    ExtractionResult,
    extract_document_text,
)


MIN_RECOMMENDED_CHARACTERS = 100

MIN_RECOMMENDED_WORDS = 20

MIN_ALPHANUMERIC_RATIO = 0.40


CHARACTER_REPLACEMENTS = str.maketrans({
    "\u00a0": " ",
    "\u200b": " ",
    "\ufeff": "",
    "\u00ad": "",
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
})


@dataclass(frozen=True)
class QualityAssessment:
    status: Literal["ok", "review_required"]
    character_count: int
    word_count: int
    alphanumeric_ratio: float
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class PreparedDocument:
    extraction: ExtractionResult
    normalized_text: str
    quality: QualityAssessment


def normalize_text(text: str) -> str:
    """
    Clean extraction artifacts while preserving
    meaningful document content.
    """

    text = (
        text
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\u2028", "\n")
        .replace("\u2029", "\n\n")
    )

    text = text.translate(
        CHARACTER_REPLACEMENTS
    )

    # Replace unnecessary control characters
    # without removing line breaks or tabs.

    text = "".join(
        " "
        if (
            unicodedata.category(char) == "Cc"
            and char not in "\n\t"
        )
        else char
        for char in text
    )

    # Preserve international characters.
    text = unicodedata.normalize("NFC", text)

    # Normalize horizontal whitespace.
    lines = [
        re.sub(r"[^\S\n]+", " ", line).strip()
        for line in text.split("\n")
    ]

    text = "\n".join(lines)

    # Keep at most one empty line between sections.
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def assess_extraction_quality(
    extraction: ExtractionResult,
    normalized_text: str,
) -> QualityAssessment:

    warnings = []

    character_count = len(normalized_text)

    word_count = len(
        normalized_text.split()
    )

    visible_characters = [
        char
        for char in normalized_text
        if not char.isspace()
    ]

    alphanumeric_count = sum(
        char.isalnum()
        for char in visible_characters
    )

    alphanumeric_ratio = (
        alphanumeric_count / len(visible_characters)
        if visible_characters
        else 0.0
    )

    if (
        character_count < MIN_RECOMMENDED_CHARACTERS
        or word_count < MIN_RECOMMENDED_WORDS
    ):
        warnings.append("short_text")

    if alphanumeric_ratio < MIN_ALPHANUMERIC_RATIO:
        warnings.append("low_alphanumeric_ratio")

    if "\ufffd" in normalized_text:
        warnings.append("replacement_characters")

    # Page information is available for PDF
    # but not for DOCX.

    if (
        extraction.page_count is not None
        and extraction.pages_with_text is not None
        and extraction.pages_with_text
        < extraction.page_count
    ):
        warnings.append("pages_without_text")

    return QualityAssessment(
        status=(
            "review_required"
            if warnings
            else "ok"
        ),
        character_count=character_count,
        word_count=word_count,
        alphanumeric_ratio=round(
            alphanumeric_ratio,
            4,
        ),
        warnings=tuple(warnings),
    )


def prepare_extracted_document(
    extraction: ExtractionResult,
) -> PreparedDocument:

    normalized_text = normalize_text(
        extraction.text
    )

    if not normalized_text:
        raise DocumentExtractionError(
            "no_usable_text",
            "No usable text remains after normalization.",
        )

    quality = assess_extraction_quality(
        extraction,
        normalized_text,
    )

    return PreparedDocument(
        extraction=extraction,
        normalized_text=normalized_text,
        quality=quality,
    )


def prepare_document(
    content: bytes,
    extension: str,
) -> PreparedDocument:

    extraction = extract_document_text(
        content,
        extension,
    )

    return prepare_extracted_document(
        extraction
    )