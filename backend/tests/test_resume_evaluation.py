import pytest

from scripts.evaluate_resume_parsing import (
    canonical,
    skill_set,
    score,
    micro_average,
    work_facts,
    project_facts,
)


def test_perfect_skill_extraction():
    result = score(
        {"python", "sql"},
        {"python", "sql"},
    )

    assert result["precision"] == 1.0
    assert result["recall"] == 1.0
    assert result["f1"] == 1.0
    assert result["exact_match"] is True


def test_incorrect_and_missing_skills():
    result = score(
        {"python", "sql", "tableau"},
        {"python", "sql", "aws"},
    )

    assert result["tp"] == 2
    assert result["fp"] == 1
    assert result["fn"] == 1

    assert result["f1"] == pytest.approx(
        0.6667
    )


def test_empty_predictions():
    result = score(
        {"python", "sql"},
        set(),
    )

    assert result["precision"] == 0
    assert result["recall"] == 0
    assert result["f1"] == 0
    assert result["fn"] == 2


def test_empty_ground_truth():
    result = score(set(), set())

    assert result["exact_match"] is True

    assert result["fp"] == 0
    assert result["fn"] == 0


def test_skill_canonicalization():
    assert canonical(
        "  Power   BI "
    ) == "power bi"

    assert skill_set([
        "Python",
        "python",
        "C++",
        "C#",
        ".NET",
    ]) == {
        "python",
        "c++",
        "c#",
        ".net",
    }


def test_employment_date_association():
    expected = (
        work_facts(
            "Company A",
            "Data Analyst",
            "2020",
            "2022",
        )
        | work_facts(
            "Company B",
            "Data Scientist",
            "2023",
            "2026",
        )
    )

    predicted = (
        work_facts(
            "Company A",
            "Data Analyst",
            "2023",
            "2022",
        )
        | work_facts(
            "Company B",
            "Data Scientist",
            "2020",
            "2026",
        )
    )

    result = score(
        expected,
        predicted,
    )

    assert result["tp"] == 6
    assert result["fp"] == 2
    assert result["fn"] == 2

    assert result["f1"] == 0.75


def test_micro_average():
    results = [
        score(
            {"python", "sql"},
            {"python", "sql"},
        ),
        score(
            {"tableau", "pandas"},
            {"tableau", "aws"},
        ),
    ]

    result = micro_average(results)

    assert result["tp"] == 3
    assert result["fp"] == 1
    assert result["fn"] == 1

    assert result["precision"] == 0.75
    assert result["recall"] == 0.75
    assert result["f1"] == 0.75

def test_perfect_project_extraction():

    expected = project_facts(
        "Shipment Monitoring Service",
        ["C#", ".NET", "C++"],
    )

    predicted = project_facts(
        "Shipment Monitoring Service",
        ["C#", ".NET", "C++"],
    )

    result = score(expected, predicted)

    assert result["tp"] == 4
    assert result["fp"] == 0
    assert result["fn"] == 0
    assert result["f1"] == 1.0


def test_missing_project_after_verification():

    expected = project_facts(
        "Shipment Monitoring Service",
        ["C#", ".NET", "C++"],
    )

    result = score(expected, set())

    assert result["tp"] == 0
    assert result["fn"] == 4
    assert result["recall"] == 0.0


def test_incorrect_project_technology():

    expected = project_facts(
        "Shipment Monitoring Service",
        ["C#", ".NET", "C++"],
    )

    predicted = project_facts(
        "Shipment Monitoring Service",
        ["C#", ".NET", "Python"],
    )

    result = score(expected, predicted)

    assert result["tp"] == 3
    assert result["fp"] == 1
    assert result["fn"] == 1
    assert result["f1"] == 0.75