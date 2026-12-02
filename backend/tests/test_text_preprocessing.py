import pytest

from app.services.document_extraction import (
    DocumentExtractionError,
    ExtractionResult,
)

from app.services.text_preprocessing import (
    normalize_text,
    prepare_extracted_document,
)


SAMPLE_TEXT = (
    "Jordan Example is a data analyst with experience "
    "in Python, SQL, machine learning, data visualization "
    "and business intelligence. Developed dashboards "
    "and analyzed retail transactions to support "
    "business decisions and operational improvements."
)


def make_extraction(
    text,
    source_format="pdf",
    page_count=1,
    pages_with_text=1,
):
    return ExtractionResult(
        text=text,
        source_format=source_format,
        extraction_method=(
            "pypdf"
            if source_format == "pdf"
            else "python-docx"
        ),
        page_count=page_count,
        pages_with_text=pages_with_text,
        character_count=len(text),
    )


def test_normalizes_whitespace():
    raw = (
        "  Technical   Skills\r\n"
        "Python\tSQL\n\n\n\n"
        "  Education  "
    )

    assert normalize_text(raw) == (
        "Technical Skills\n"
        "Python SQL\n\n"
        "Education"
    )


def test_normalizes_ligatures_and_artifacts():
    raw = "\ufeffﬁnancial\u00a0analysis\u00ad"

    assert normalize_text(raw) == (
        "financial analysis"
    )


def test_preserves_technical_skills():
    raw = "C++, C#, .NET, Python 3.14, R, SQL"

    assert normalize_text(raw) == raw


def test_preserves_international_characters():
    raw = "Résumé, डेटा विज्ञान, José, 中文"

    assert normalize_text(raw) == raw


def test_normalization_is_idempotent():
    raw = "  ﬁnancial   analysis\n\n\nPython  "

    normalized = normalize_text(raw)

    assert normalize_text(normalized) == normalized


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   \n\t ",
        "\ufeff\u00ad",
    ],
)
def test_rejects_empty_normalized_text(text):
    extraction = make_extraction(text)

    with pytest.raises(
        DocumentExtractionError
    ) as error:
        prepare_extracted_document(extraction)

    assert error.value.code == "no_usable_text"


def test_good_quality_document():
    result = prepare_extracted_document(
        make_extraction(SAMPLE_TEXT)
    )

    assert result.quality.status == "ok"

    assert result.quality.warnings == ()

    assert result.quality.character_count == len(
        result.normalized_text
    )

    assert result.quality.word_count == len(
        result.normalized_text.split()
    )

    assert result.extraction.text == SAMPLE_TEXT


def test_short_document_requires_review():
    result = prepare_extracted_document(
        make_extraction("Python SQL")
    )

    assert result.quality.status == (
        "review_required"
    )

    assert "short_text" in (
        result.quality.warnings
    )


def test_low_alphanumeric_ratio():
    result = prepare_extracted_document(
        make_extraction("!!! ### $$$ %%%")
    )

    assert "low_alphanumeric_ratio" in (
        result.quality.warnings
    )

    assert result.quality.alphanumeric_ratio == 0


def test_replacement_characters_warning():
    result = prepare_extracted_document(
        make_extraction(
            SAMPLE_TEXT + "\ufffd"
        )
    )

    assert "replacement_characters" in (
        result.quality.warnings
    )


def test_partial_pdf_extraction():
    extraction = make_extraction(
        SAMPLE_TEXT,
        page_count=3,
        pages_with_text=1,
    )

    result = prepare_extracted_document(
        extraction
    )

    assert result.quality.status == (
        "review_required"
    )

    assert "pages_without_text" in (
        result.quality.warnings
    )


def test_docx_without_page_metadata():
    extraction = make_extraction(
        SAMPLE_TEXT,
        source_format="docx",
        page_count=None,
        pages_with_text=None,
    )

    result = prepare_extracted_document(
        extraction
    )

    assert result.quality.status == "ok"

    assert "pages_without_text" not in (
        result.quality.warnings
    )