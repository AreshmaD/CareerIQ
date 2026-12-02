import io

import pytest

from pypdf import PdfWriter

from pypdf.generic import (
    DictionaryObject,
    DecodedStreamObject,
    NameObject,
)

from app.services import document_extraction

from app.services.document_extraction import (
    MAX_PDF_PAGES,
    DocumentExtractionError,
    extract_pdf_text,
)

from docx import Document

from app.services.document_extraction import (
    extract_docx_text,
    extract_document_text,
)

from app.services.text_preprocessing import (
    prepare_document,
)

def make_pdf(
    page_texts,
    encrypted=False,
):
    writer = PdfWriter()

    for text in page_texts:
        page = writer.add_blank_page(
            width=612,
            height=792,
        )

        if text:
            font = DictionaryObject({
                NameObject("/Type"):
                    NameObject("/Font"),

                NameObject("/Subtype"):
                    NameObject("/Type1"),

                NameObject("/BaseFont"):
                    NameObject("/Helvetica"),
            })

            page[NameObject("/Resources")] = (
                DictionaryObject({
                    NameObject("/Font"):
                        DictionaryObject({
                            NameObject("/F1"): font,
                        }),
                })
            )

            escaped = (
                text
                .replace("\\", "\\\\")
                .replace("(", "\\(")
                .replace(")", "\\)")
            )

            stream = DecodedStreamObject()

            stream.set_data(
                (
                    "BT /F1 12 Tf "
                    "72 720 Td "
                    f"({escaped}) Tj ET"
                ).encode("ascii")
            )

            page.replace_contents(stream)

    if encrypted:
        writer.encrypt(
            "test-password",
            algorithm="RC4-128",
        )

    buffer = io.BytesIO()

    writer.write(buffer)

    return buffer.getvalue()


def test_extract_pdf_text():
    content = make_pdf([
        "Jordan Example - Data Analyst"
    ])

    result = extract_pdf_text(content)

    assert "Jordan Example" in result.text

    assert "Data Analyst" in result.text

    assert result.source_format == "pdf"

    assert result.extraction_method == "pypdf"

    assert result.page_count == 1

    assert result.pages_with_text == 1

    assert result.character_count == len(
        result.text
    )


def test_extract_multiple_pages():
    content = make_pdf([
        "Technical Skills: Python SQL",
        "",
        "Education: Data Science",
    ])

    result = extract_pdf_text(content)

    assert result.page_count == 3

    assert result.pages_with_text == 2

    assert "Python SQL" in result.text

    assert "Data Science" in result.text

    assert result.text.index(
        "Technical Skills"
    ) < result.text.index(
        "Education"
    )


def test_blank_pdf_has_no_extractable_text():
    content = make_pdf([""])

    with pytest.raises(
        DocumentExtractionError
    ) as error:

        extract_pdf_text(content)

    assert error.value.code == (
        "no_extractable_text"
    )


def test_encrypted_pdf_is_rejected():
    content = make_pdf(
        ["Confidential resume"],
        encrypted=True,
    )

    with pytest.raises(
        DocumentExtractionError
    ) as error:

        extract_pdf_text(content)

    assert error.value.code == "encrypted_pdf"


@pytest.mark.parametrize(
    "content, expected_code",
    [
        (b"", "empty_document"),

        (
            b"%PDF-1.7\nInvalid document",
            "pdf_extraction_failed",
        ),
    ],
)
def test_invalid_pdf(
    content,
    expected_code,
):
    with pytest.raises(
        DocumentExtractionError
    ) as error:

        extract_pdf_text(content)

    assert error.value.code == expected_code


def test_pdf_page_limit():
    content = make_pdf(
        ["Sample resume"] * (
            MAX_PDF_PAGES + 1
        )
    )

    with pytest.raises(
        DocumentExtractionError
    ) as error:

        extract_pdf_text(content)

    assert error.value.code == (
        "page_limit_exceeded"
    )


def test_extracted_character_limit(
    monkeypatch,
):
    monkeypatch.setattr(
        document_extraction,
        "MAX_EXTRACTED_CHARACTERS",
        10,
    )

    content = make_pdf([
        "Python SQL Machine Learning"
    ])

    with pytest.raises(
        DocumentExtractionError
    ) as error:

        extract_pdf_text(content)

    assert error.value.code == (
        "text_limit_exceeded"
    )


def test_pdf_page_stream_limit(
    monkeypatch,
):
    monkeypatch.setattr(
        document_extraction,
        "MAX_PAGE_STREAM_BYTES",
        10,
    )

    content = make_pdf([
        "Sample resume"
    ])

    with pytest.raises(
        DocumentExtractionError
    ) as error:

        extract_pdf_text(content)

    assert error.value.code == (
        "page_stream_too_large"
    )

def make_docx_document(document):
    buffer = io.BytesIO()

    document.save(buffer)

    return buffer.getvalue()


def test_extract_docx_paragraphs():
    document = Document()

    document.add_heading(
        "Jordan Example",
        level=1,
    )

    document.add_paragraph(
        "Associate Data Analyst"
    )

    document.add_paragraph(
        "Python, SQL and Tableau"
    )

    content = make_docx_document(document)

    result = extract_docx_text(content)

    assert "Jordan Example" in result.text

    assert "Associate Data Analyst" in result.text

    assert "Python, SQL and Tableau" in result.text

    assert result.source_format == "docx"

    assert result.extraction_method == "python-docx"

    assert result.page_count is None

    assert result.pages_with_text is None

    assert result.character_count == len(
        result.text
    )

def test_docx_preserves_document_order():
    document = Document()

    document.add_paragraph("Technical Skills")

    table = document.add_table(
        rows=1,
        cols=2,
    )

    table.cell(0, 0).text = "Python"

    table.cell(0, 1).text = "SQL"

    document.add_paragraph("Education")

    result = extract_docx_text(
        make_docx_document(document)
    )

    assert result.text.splitlines() == [
        "Technical Skills",
        "Python",
        "SQL",
        "Education",
    ]

def test_extract_nested_docx_tables():
    document = Document()

    table = document.add_table(
        rows=1,
        cols=1,
    )

    cell = table.cell(0, 0)

    cell.text = "Work Experience"

    nested_table = cell.add_table(
        rows=1,
        cols=1,
    )

    nested_table.cell(0, 0).text = (
        "Data Analyst Intern"
    )

    result = extract_docx_text(
        make_docx_document(document)
    )

    assert "Work Experience" in result.text

    assert "Data Analyst Intern" in result.text

def test_docx_merged_cells_are_not_duplicated():
    document = Document()

    table = document.add_table(
        rows=2,
        cols=2,
    )

    merged = table.cell(0, 0).merge(
        table.cell(0, 1)
    )

    merged.text = "Technical Skills"

    table.cell(1, 0).text = "Python"

    table.cell(1, 1).text = "SQL"

    result = extract_docx_text(
        make_docx_document(document)
    )

    assert result.text.count(
        "Technical Skills"
    ) == 1

    assert "Python" in result.text

    assert "SQL" in result.text

def test_blank_docx_has_no_extractable_text():
    document = Document()

    with pytest.raises(
        DocumentExtractionError
    ) as error:

        extract_docx_text(
            make_docx_document(document)
        )

    assert error.value.code == (
        "no_extractable_text"
    )

@pytest.mark.parametrize(
    "content, expected_code",
    [
        (b"", "empty_document"),

        (
            b"This is not a Word document.",
            "invalid_docx",
        ),
    ],
)
def test_invalid_docx_extraction(
    content,
    expected_code,
):
    with pytest.raises(
        DocumentExtractionError
    ) as error:

        extract_docx_text(content)

    assert error.value.code == expected_code

def test_docx_file_size_limit(monkeypatch):
    document = Document()

    document.add_paragraph("Sample resume")

    content = make_docx_document(document)

    monkeypatch.setattr(
        document_extraction,
        "MAX_FILE_SIZE",
        10,
    )

    with pytest.raises(
        DocumentExtractionError
    ) as error:

        extract_docx_text(content)

    assert error.value.code == "file_too_large"

def test_docx_character_limit(monkeypatch):
    document = Document()

    document.add_paragraph(
        "Python SQL Machine Learning"
    )

    monkeypatch.setattr(
        document_extraction,
        "MAX_EXTRACTED_CHARACTERS",
        10,
    )

    with pytest.raises(
        DocumentExtractionError
    ) as error:

        extract_docx_text(
            make_docx_document(document)
        )

    assert error.value.code == (
        "text_limit_exceeded"
    )

def test_docx_table_depth_limit(monkeypatch):
    document = Document()

    table = document.add_table(
        rows=1,
        cols=1,
    )

    nested = table.cell(0, 0).add_table(
        rows=1,
        cols=1,
    )

    nested.cell(0, 0).text = "Nested content"

    monkeypatch.setattr(
        document_extraction,
        "MAX_DOCX_TABLE_DEPTH",
        1,
    )

    with pytest.raises(
        DocumentExtractionError
    ) as error:

        extract_docx_text(
            make_docx_document(document)
        )

    assert error.value.code == (
        "table_depth_exceeded"
    )

def test_docx_block_limit(monkeypatch):
    document = Document()

    document.add_paragraph("First paragraph")

    document.add_paragraph("Second paragraph")

    monkeypatch.setattr(
        document_extraction,
        "MAX_DOCX_BLOCKS",
        1,
    )

    with pytest.raises(
        DocumentExtractionError
    ) as error:

        extract_docx_text(
            make_docx_document(document)
        )

    assert error.value.code == (
        "block_limit_exceeded"
    )

@pytest.mark.parametrize(
    "extension",
    [".pdf", ".docx"],
)
def test_unified_document_extraction(extension):

    if extension == ".pdf":
        content = make_pdf([
            "Python and SQL"
        ])

    else:
        document = Document()

        document.add_paragraph(
            "Python and SQL"
        )

        content = make_docx_document(document)

    result = extract_document_text(
        content,
        extension,
    )

    assert "Python and SQL" in result.text

    assert result.source_format == (
        extension.lstrip(".")
    )


def test_unsupported_extraction_format():
    with pytest.raises(
        DocumentExtractionError
    ) as error:

        extract_document_text(
            b"Sample resume",
            ".txt",
        )

    assert error.value.code == (
        "unsupported_format"
    )

@pytest.mark.parametrize(
    "extension",
    [".pdf", ".docx"],
)
def test_document_preparation_pipeline(extension):
    text = "Technical Skills: Python   SQL"

    if extension == ".pdf":
        content = make_pdf([text])

    else:
        document = Document()

        document.add_paragraph(text)

        content = make_docx_document(document)

    result = prepare_document(
        content,
        extension,
    )

    assert result.normalized_text == (
        "Technical Skills: Python SQL"
    )

    assert result.extraction.source_format == (
        extension.lstrip(".")
    )

    assert result.quality.character_count == len(
        result.normalized_text
    )

    assert result.quality.status == (
        "review_required"
    )