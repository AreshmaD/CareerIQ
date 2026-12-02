import io

import pytest

import json

from time import perf_counter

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

def make_evaluation_pdf(pages):
    writer = PdfWriter()

    for lines in pages:
        page = writer.add_blank_page(
            width=612,
            height=792,
        )

        if not lines:
            continue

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

        commands = []

        for x, y, text in lines:
            escaped = (
                text
                .replace("\\", "\\\\")
                .replace("(", "\\(")
                .replace(")", "\\)")
            )

            commands.append(
                f"BT /F1 10 Tf "
                f"1 0 0 1 {x} {y} Tm "
                f"({escaped}) Tj ET"
            )

        stream = DecodedStreamObject()

        stream.set_data(
            "\n".join(commands).encode("ascii")
        )

        page.replace_contents(stream)

    buffer = io.BytesIO()

    writer.write(buffer)

    return buffer.getvalue()


SINGLE_COLUMN_LINES = [
    (50, 750, "Jordan Example"),
    (50, 730, "Associate Data Analyst"),

    (50, 690, "Technical Skills"),
    (50, 675, "Python, SQL, Tableau and Power BI"),

    (50, 640, "Work Experience"),
    (50, 625, "Developed dashboards for retail analytics"),
    (50, 610, "Analyzed customer transaction data"),

    (50, 575, "Education"),
    (50, 560, "MS in Data Science"),

    (50, 525, "Projects"),
    (50, 510, "Machine learning demand forecasting"),
]


TWO_COLUMN_LINES = [
    (50, 750, "Jordan Example"),
    (50, 730, "Associate Data Analyst"),

    (50, 690, "Technical Skills"),
    (320, 690, "Work Experience"),

    (50, 675, "Python, SQL and Tableau"),
    (320, 675, "Developed retail dashboards"),

    (50, 640, "Education"),
    (320, 640, "Projects"),

    (50, 625, "MS in Data Science"),
    (320, 625, "Machine learning forecasting"),

    (320, 610, "Analyzed customer transaction data"),
]

def make_evaluation_case(case_id):

    if case_id in ("E01", "E03"):
        pages = [SINGLE_COLUMN_LINES]

        if case_id == "E03":
            pages.append([])

        return {
            "content": make_evaluation_pdf(pages),
            "extension": ".pdf",
            "expected_phrases": [
                "Jordan Example",
                "Technical Skills",
                "Python, SQL, Tableau and Power BI",
                "Work Experience",
                "Education",
                "MS in Data Science",
                "Projects",
                "Machine learning demand forecasting",
            ],
            "expected_warnings": (
                ["pages_without_text"]
                if case_id == "E03"
                else []
            ),
            "require_order": True,
        }

    if case_id == "E02":
        return {
            "content": make_evaluation_pdf(
                [TWO_COLUMN_LINES]
            ),
            "extension": ".pdf",
            "expected_phrases": [
                "Jordan Example",
                "Technical Skills",
                "Python, SQL and Tableau",
                "Education",
                "MS in Data Science",
                "Work Experience",
                "Developed retail dashboards",
                "Projects",
                "Machine learning forecasting",
            ],
            "expected_warnings": [],
            "require_order": False,
        }

    document = Document()

    if case_id == "E04":
        document.add_heading(
            "Jordan Example",
            level=1,
        )

        document.add_paragraph(
            "Associate Data Analyst with experience "
            "in retail analytics and business intelligence."
        )

        document.add_heading(
            "Technical Skills",
            level=2,
        )

        table = document.add_table(
            rows=2,
            cols=2,
        )

        table.cell(0, 0).text = "Programming"
        table.cell(0, 1).text = "Python, SQL"

        table.cell(1, 0).text = "Visualization"
        table.cell(1, 1).text = "Tableau, Power BI"

        document.add_heading(
            "Education",
            level=2,
        )

        document.add_paragraph(
            "MS in Data Science"
        )

        expected_phrases = [
            "Jordan Example",
            "Technical Skills",
            "Programming",
            "Python, SQL",
            "Visualization",
            "Tableau, Power BI",
            "Education",
            "MS in Data Science",
        ]

        expected_warnings = []

    elif case_id == "E05":
        document.add_heading(
            "Résumé – José Example",
            level=1,
        )

        document.add_paragraph(
            "International data analyst with experience "
            "in Python, SQL, Tableau and machine learning."
        )

        document.add_paragraph(
            "Languages and education: "
            "Français, डेटा विज्ञान, 中文."
        )

        document.add_paragraph(
            "Developed dashboards and analyzed "
            "customer transactions."
        )

        expected_phrases = [
            "Résumé",
            "José Example",
            "Python",
            "Français",
            "डेटा विज्ञान",
            "中文",
        ]

        expected_warnings = []

    elif case_id == "E06":
        document.add_paragraph("Python SQL")

        expected_phrases = [
            "Python",
            "SQL",
        ]

        expected_warnings = ["short_text"]

    else:
        raise ValueError(
            f"Unknown evaluation case: {case_id}"
        )

    return {
        "content": make_docx_document(document),
        "extension": ".docx",
        "expected_phrases": expected_phrases,
        "expected_warnings": expected_warnings,
        "require_order": True,
    }

def comparable_text(text):
    return " ".join(
        text.casefold().split()
    )


@pytest.mark.parametrize(
    "case_id",
    [
        "E01",
        "E02",
        "E03",
        "E04",
        "E05",
        "E06",
    ],
)
def test_extraction_evaluation(case_id):
    case = make_evaluation_case(case_id)

    start = perf_counter()

    result = prepare_document(
        content=case["content"],
        extension=case["extension"],
    )

    elapsed_ms = (
        perf_counter() - start
    ) * 1000

    actual_text = comparable_text(
        result.normalized_text
    )

    expected_phrases = case[
        "expected_phrases"
    ]

    missing = [
        phrase
        for phrase in expected_phrases
        if comparable_text(phrase)
        not in actual_text
    ]

    recall = (
        len(expected_phrases) - len(missing)
    ) / len(expected_phrases) * 100

    positions = [
        actual_text.find(
            comparable_text(phrase)
        )
        for phrase in expected_phrases
    ]

    reading_order_correct = (
        not missing
        and positions == sorted(positions)
    )

    actual_warnings = sorted(
        result.quality.warnings
    )

    expected_warnings = sorted(
        case["expected_warnings"]
    )

    report = {
        "case_id": case_id,
        "format": result.extraction.source_format,
        "phrase_recall_pct": round(recall, 2),
        "missing_phrases": missing,
        "reading_order_correct": reading_order_correct,
        "quality_status": result.quality.status,
        "quality_warnings": actual_warnings,
        "warnings_correct": (
            actual_warnings == expected_warnings
        ),
        "characters": result.quality.character_count,
        "words": result.quality.word_count,
        "elapsed_ms": round(elapsed_ms, 2),
    }

    print(
        "\nEVALUATION:",
        json.dumps(report, ensure_ascii=False),
    )

    assert recall == 100.0, (
        f"Missing expected phrases: {missing}"
    )

    assert actual_warnings == expected_warnings

    expected_status = (
        "review_required"
        if expected_warnings
        else "ok"
    )

    assert result.quality.status == expected_status

    if case["require_order"]:
        assert reading_order_correct

@pytest.mark.parametrize(
    "case_id, expected_code",
    [
        ("E07", "no_extractable_text"),
        ("E08", "encrypted_pdf"),
        ("E09", "no_extractable_text"),
        ("E10", "pdf_extraction_failed"),
    ],
)
def test_extraction_evaluation_failures(
    case_id,
    expected_code,
):
    extension = ".pdf"

    if case_id == "E07":
        content = make_pdf([""])

    elif case_id == "E08":
        content = make_pdf(
            ["Confidential sample resume"],
            encrypted=True,
        )

    elif case_id == "E09":
        extension = ".docx"

        content = make_docx_document(
            Document()
        )

    else:
        content = b"%PDF-1.7\nMalformed document"

    start = perf_counter()

    with pytest.raises(
        DocumentExtractionError
    ) as error:
        prepare_document(
            content=content,
            extension=extension,
        )

    elapsed_ms = (
        perf_counter() - start
    ) * 1000

    actual_code = error.value.code

    report = {
        "case_id": case_id,
        "format": extension.lstrip("."),
        "expected_error": expected_code,
        "actual_error": actual_code,
        "correctly_rejected": (
            actual_code == expected_code
        ),
        "elapsed_ms": round(elapsed_ms, 2),
    }

    print(
        "\nEVALUATION:",
        json.dumps(report),
    )

    assert actual_code == expected_code

