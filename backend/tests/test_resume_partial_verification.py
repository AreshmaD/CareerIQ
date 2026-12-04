from pydantic import BaseModel

from app.ai.resume_verifier import (
    verify_grouped_record,
    retain_supported_work_experience,
)


class ExampleWorkExperience(BaseModel):
    title: str
    company: str
    highlights: list[str]
    evidence: list[str]


SOURCE = (
    "Engineer at Example Company. "
    "Developed data pipelines."
)

PATH = "work_experience[0]"


def make_record(**overrides):
    data = {
        "title": "Engineer",
        "company": "Example Company",
        "highlights": [
            "Developed data pipelines",
            "Led a team of 20 engineers",
        ],
        "evidence": [SOURCE],
    }

    data.update(overrides)

    return ExampleWorkExperience(**data)


def test_retain_supported_employment_fields():

    record = make_record()

    failures = verify_grouped_record(
        record,
        SOURCE,
        PATH,
    )

    cleaned = retain_supported_work_experience(
        record,
        SOURCE,
        PATH,
        failures,
    )

    assert cleaned is not None

    assert cleaned.title == "Engineer"

    assert cleaned.company == "Example Company"

    assert cleaned.highlights == [
        "Developed data pipelines"
    ]

    assert verify_grouped_record(
        cleaned,
        SOURCE,
        PATH,
    ) == []

    # Original extracted record remains unchanged.

    assert len(record.highlights) == 2

    # Original verification issue remains available.

    assert len(failures) == 1


def test_remove_all_unsupported_highlights():

    record = make_record(
        highlights=[
            "Led a team of 20 engineers",
            "Increased revenue by 50%",
        ],
    )

    failures = verify_grouped_record(
        record,
        SOURCE,
        PATH,
    )

    cleaned = retain_supported_work_experience(
        record,
        SOURCE,
        PATH,
        failures,
    )

    assert cleaned is not None

    assert cleaned.highlights == []

    assert cleaned.company == "Example Company"


def test_unsupported_company_rejects_record():

    record = make_record(
        company="Fabricated Company",
    )

    failures = verify_grouped_record(
        record,
        SOURCE,
        PATH,
    )

    cleaned = retain_supported_work_experience(
        record,
        SOURCE,
        PATH,
        failures,
    )

    assert cleaned is None


def test_fabricated_evidence_rejects_record():

    record = make_record(
        evidence=[
            "Engineer at a fabricated organization."
        ],
    )

    failures = verify_grouped_record(
        record,
        SOURCE,
        PATH,
    )

    cleaned = retain_supported_work_experience(
        record,
        SOURCE,
        PATH,
        failures,
    )

    assert cleaned is None