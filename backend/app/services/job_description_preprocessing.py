from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Literal

from app.services.text_preprocessing import (
    normalize_text,
)


JOB_DESCRIPTION_PREPROCESSING_VERSION = "1.0"

MAX_INPUT_CHARACTERS = 200_000

MIN_TEXT_CHARACTERS = 100

MIN_WORD_COUNT = 20

MIN_ALPHANUMERIC_RATIO = 0.4


# ==================================================
# 1. DATA TYPES
# ==================================================


SourceFormat = Literal[
    "text",
    "html",
]


SectionType = Literal[
    "overview",
    "responsibilities",
    "required_qualifications",
    "preferred_qualifications",
    "qualifications",
    "benefits",
    "compensation",
    "about_company",
    "other",
]


QualityStatus = Literal[
    "ok",
    "review_required",
]


# ==================================================
# 2. ERROR HANDLING
# ==================================================


class JobDescriptionPreprocessingError(ValueError):

    def __init__(
        self,
        code: str,
        message: str,
    ):

        self.code = code

        super().__init__(message)


# ==================================================
# 3. STRUCTURED PREPROCESSING RESULTS
# ==================================================


@dataclass(frozen=True)
class JobDescriptionSection:

    section_type: SectionType

    heading: str | None

    text: str

    start_line: int

    end_line: int


@dataclass(frozen=True)
class JobDescriptionQuality:

    status: QualityStatus

    character_count: int

    word_count: int

    alphanumeric_ratio: float

    warnings: tuple[str, ...]


@dataclass(frozen=True)
class PreparedJobDescription:

    source_format: SourceFormat

    normalized_text: str

    sections: tuple[
        JobDescriptionSection, ...
    ]

    quality: JobDescriptionQuality

    preprocessing_version: str = (
        JOB_DESCRIPTION_PREPROCESSING_VERSION
    )


# ==================================================
# 4. HTML TEXT EXTRACTION
# ==================================================


class JobDescriptionHTMLParser(HTMLParser):

    BLOCK_TAGS = {
        "address",
        "article",
        "blockquote",
        "br",
        "dd",
        "div",
        "dl",
        "dt",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "footer",
        "hr",
        "li",
        "main",
        "ol",
        "p",
        "section",
        "table",
        "tbody",
        "td",
        "th",
        "thead",
        "tr",
        "ul",
    }

    IGNORED_TAGS = {
        "script",
        "style",
        "head",
        "noscript",
        "template",
    }

    def __init__(self):

        super().__init__(
            convert_charrefs=True
        )

        self.parts: list[str] = []

        self.ignored_tags: list[str] = []

    def handle_starttag(
        self,
        tag,
        attrs,
    ):

        if tag in self.IGNORED_TAGS:

            self.ignored_tags.append(tag)

            return

        if self.ignored_tags:

            return

        if tag in self.BLOCK_TAGS:

            self.parts.append("\n")

        if tag == "li":

            self.parts.append("- ")

    def handle_endtag(self, tag):

        if self.ignored_tags:

            if tag == self.ignored_tags[-1]:

                self.ignored_tags.pop()

            return

        if tag in self.BLOCK_TAGS:

            self.parts.append("\n")

    def handle_startendtag(
        self,
        tag,
        attrs,
    ):

        if tag in self.IGNORED_TAGS:

            return

        self.handle_starttag(
            tag,
            attrs,
        )

        self.handle_endtag(tag)

    def handle_data(self, data):

        if not self.ignored_tags:

            self.parts.append(data)

    def get_text(self):

        return "".join(self.parts)


def extract_html_text(html_text: str) -> str:

    parser = JobDescriptionHTMLParser()

    try:

        parser.feed(html_text)

        parser.close()

    except (ValueError, AssertionError) as exc:

        raise JobDescriptionPreprocessingError(
            "invalid_html",
            "Unable to extract job description HTML.",
        ) from exc

    return parser.get_text()


# ==================================================
# 5. SECTION HEADING DEFINITIONS
# ==================================================


SECTION_HEADINGS: dict[str, SectionType] = {

    # Overview

    "overview": "overview",

    "job overview": "overview",

    "job summary": "overview",

    "position summary": "overview",

    "role summary": "overview",

    "about the role": "overview",

    "about the position": "overview",

    # Responsibilities

    "responsibilities": "responsibilities",

    "key responsibilities": "responsibilities",

    "job responsibilities": "responsibilities",

    "essential duties": "responsibilities",

    "duties and responsibilities": "responsibilities",

    "what you'll do": "responsibilities",

    "what you will do": "responsibilities",

    "your responsibilities": "responsibilities",

    # Required qualifications

    "required qualifications": (
        "required_qualifications"
    ),

    "minimum qualifications": (
        "required_qualifications"
    ),

    "basic qualifications": (
        "required_qualifications"
    ),

    "required skills": (
        "required_qualifications"
    ),

    "minimum requirements": (
        "required_qualifications"
    ),

    "must have": (
        "required_qualifications"
    ),

    "must-have skills": (
        "required_qualifications"
    ),

    # Preferred qualifications

    "preferred qualifications": (
        "preferred_qualifications"
    ),

    "desired qualifications": (
        "preferred_qualifications"
    ),

    "preferred skills": (
        "preferred_qualifications"
    ),

    "nice to have": (
        "preferred_qualifications"
    ),

    "nice-to-have skills": (
        "preferred_qualifications"
    ),

    "bonus qualifications": (
        "preferred_qualifications"
    ),

    # General qualifications

    "qualifications": "qualifications",

    "requirements": "qualifications",

    "what you bring": "qualifications",

    "what we're looking for": "qualifications",

    "skills and qualifications": "qualifications",

    # Benefits

    "benefits": "benefits",

    "employee benefits": "benefits",

    "what we offer": "benefits",

    # Compensation

    "compensation": "compensation",

    "salary": "compensation",

    "salary range": "compensation",

    "pay range": "compensation",

    # Company information

    "about us": "about_company",

    "about the company": "about_company",

    "company overview": "about_company",

    # Other information

    "additional information": "other",

    "equal employment opportunity": "other",

    "application instructions": "other",

    "how to apply": "other",
}


# ==================================================
# 6. SECTION IDENTIFICATION
# ==================================================


def identify_heading(
    line: str,
) -> SectionType | None:

    candidate = (
        line.strip()
        .rstrip(":")
        .strip()
        .casefold()
        .replace("’", "'")
    )

    candidate = " ".join(
        candidate.split()
    )

    return SECTION_HEADINGS.get(candidate)


def identify_sections(
    normalized_text: str,
) -> tuple[JobDescriptionSection, ...]:

    lines = normalized_text.splitlines()

    sections: list[
        JobDescriptionSection
    ] = []

    current_type: SectionType = "overview"

    current_heading: str | None = None

    current_start = 1

    current_lines: list[str] = []

    def flush_section(end_line: int):

        content = "\n".join(
            current_lines
        ).strip()

        if not content and current_heading is None:

            return

        sections.append(
            JobDescriptionSection(
                section_type=current_type,
                heading=current_heading,
                text=content,
                start_line=current_start,
                end_line=end_line,
            )
        )

    for line_number, line in enumerate(
        lines,
        start=1,
    ):

        section_type = identify_heading(line)

        if section_type is not None:

            flush_section(
                line_number - 1
            )

            current_type = section_type

            current_heading = line.strip()

            current_start = line_number

            current_lines = []

        else:

            current_lines.append(line)

    flush_section(len(lines))

    return tuple(sections)


# ==================================================
# 7. QUALITY ASSESSMENT
# ==================================================


def assess_job_description_quality(
    normalized_text: str,
) -> JobDescriptionQuality:

    character_count = len(
        normalized_text
    )

    word_count = len(
        normalized_text.split()
    )

    alphanumeric_count = sum(
        character.isalnum()
        for character in normalized_text
    )

    alphanumeric_ratio = (
        alphanumeric_count / character_count
        if character_count
        else 0.0
    )

    warnings: list[str] = []

    if (
        character_count < MIN_TEXT_CHARACTERS
        or word_count < MIN_WORD_COUNT
    ):

        warnings.append("short_text")

    if (
        alphanumeric_ratio
        < MIN_ALPHANUMERIC_RATIO
    ):

        warnings.append(
            "low_alphanumeric_ratio"
        )

    if "\ufffd" in normalized_text:

        warnings.append(
            "replacement_characters"
        )

    status: QualityStatus = (
        "review_required"
        if warnings
        else "ok"
    )

    return JobDescriptionQuality(
        status=status,
        character_count=character_count,
        word_count=word_count,
        alphanumeric_ratio=round(
            alphanumeric_ratio,
            4,
        ),
        warnings=tuple(warnings),
    )


# ==================================================
# 8. MAIN PREPROCESSING PIPELINE
# ==================================================


def prepare_job_description(
    raw_text: str,
    source_format: SourceFormat = "text",
) -> PreparedJobDescription:

    if not isinstance(raw_text, str):

        raise JobDescriptionPreprocessingError(
            "invalid_input",
            "Job description must be a string.",
        )

    if source_format not in {"text", "html"}:

        raise JobDescriptionPreprocessingError(
            "unsupported_format",
            "Only text and HTML are supported.",
        )

    if not raw_text.strip():

        raise JobDescriptionPreprocessingError(
            "empty_job_description",
            "Job description cannot be empty.",
        )

    if len(raw_text) > MAX_INPUT_CHARACTERS:

        raise JobDescriptionPreprocessingError(
            "input_too_large",
            "Job description exceeds the input limit.",
        )

    if source_format == "html":

        extracted_text = extract_html_text(
            raw_text
        )

    else:

        extracted_text = raw_text

    normalized_text = normalize_text(
        extracted_text
    )

    if not normalized_text.strip():

        raise JobDescriptionPreprocessingError(
            "no_usable_text",
            "Job description contains no usable text.",
        )

    if len(normalized_text) > MAX_INPUT_CHARACTERS:

        raise JobDescriptionPreprocessingError(
            "input_too_large",
            "Normalized job description exceeds the input limit.",
        )

    sections = identify_sections(
        normalized_text
    )

    quality = assess_job_description_quality(
        normalized_text
    )

    return PreparedJobDescription(
        source_format=source_format,
        normalized_text=normalized_text,
        sections=sections,
        quality=quality,
    )