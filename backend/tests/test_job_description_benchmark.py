import hashlib
import json

from copy import deepcopy
from unittest.mock import Mock

import pytest

from app.ai.config import OllamaConfig

from app.ai.ollama_client import (
    OllamaClient,
    OllamaError,
)

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.ai.job_description_benchmark import (
    load_dataset,
    run_benchmark,
    save_report,
)


# ==================================================
# 1. BENCHMARK TEST DATA
# ==================================================


def make_dataset():

    return {
        "benchmark_version": "1.0",

        "dataset_type": "synthetic_test",

        "cases": [
            {
                "id": "JD01",

                "name": "Test Data Scientist",

                "category": "standard",

                "source_format": "text",

                "source": (
                    "Data Scientist\n"
                    "Example Analytics\n\n"
                    "About the Role:\n"
                    "Develop reliable analytical "
                    "solutions for business teams.\n\n"
                    "Required Qualifications:\n"
                    "Python and SQL programming "
                    "experience."
                ),

                "expected": {
                    "skill_requirements": [
                        {
                            "skills": [
                                "Python",
                                "SQL",
                            ],

                            "relationship": "all_of",

                            "level": "required",
                        }
                    ],

                    "experience_requirements": [],

                    "education_requirements": [],

                    "excluded_skills": [],

                    "review_required": False,
                },
            }
        ],
    }


def make_profile():

    return JobDescriptionProfile.model_validate({
        "job_title": None,
        "company": None,
        "location": None,
        "employment_type": None,
        "work_arrangement": None,
        "summary": None,

        "responsibilities": [],

        "skill_requirements": [
            {
                "skills": ["Python", "SQL"],

                # Deliberate extraction errors.

                "relationship": "any_of",

                "level": "preferred",

                "evidence": [
                    "Python and SQL programming "
                    "experience."
                ],
            }
        ],

        "experience_requirements": [],

        "education_requirements": [],

        "certification_requirements": [],

        "other_qualifications": [],
    })


def make_client():

    client = Mock(spec=OllamaClient)

    client.config = OllamaConfig(
        model="gpt-oss:20b",
        num_ctx=32768,
        num_predict=8192,
        read_timeout=300.0,
    )

    client.chat_structured.return_value = (
        make_profile()
    )

    return client


def make_two_cases():

    dataset = make_dataset()

    second = deepcopy(
        dataset["cases"][0]
    )

    second["id"] = "JD02"

    dataset["cases"].append(second)

    return dataset


def evaluate(dataset, client, **kwargs):

    return run_benchmark(
        dataset=dataset,
        dataset_hash="a" * 64,
        client=client,
        **kwargs,
    )


# ==================================================
# 2. DATASET LOADING
# ==================================================


def test_load_dataset_and_hash(tmp_path):

    path = tmp_path / "benchmark.json"

    dataset = make_dataset()

    path.write_text(
        json.dumps(dataset),
        encoding="utf-8",
    )

    loaded, dataset_hash = load_dataset(
        path
    )

    assert loaded == dataset

    assert dataset_hash == hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def test_duplicate_case_ids_are_rejected(
    tmp_path,
):

    dataset = make_dataset()

    dataset["cases"].append(
        deepcopy(dataset["cases"][0])
    )

    path = tmp_path / "duplicate.json"

    path.write_text(
        json.dumps(dataset),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Duplicate benchmark case",
    ):

        load_dataset(path)


# ==================================================
# 3. RAW VERSUS VERIFIED EVALUATION
# ==================================================


def test_raw_and_verified_use_one_inference():

    client = make_client()

    report = evaluate(
        make_dataset(),
        client,
    )

    client.chat_structured.assert_called_once()

    assert report["execution"][
        "completed_cases"
    ] == 1

    assert report["raw"][
        "skills"
    ]["f1"] == 1.0

    assert report["verified"][
        "skills"
    ]["f1"] == 1.0

    assert report["raw"][
        "classification"
    ]["end_to_end_accuracy"] == 0.0

    assert report["verified"][
        "classification"
    ]["end_to_end_accuracy"] == 1.0

    assert report["raw"][
        "relationship"
    ]["end_to_end_accuracy"] == 0.0

    assert report["verified"][
        "relationship"
    ]["end_to_end_accuracy"] == 1.0

    assert report["improvement"][
        "relationship"
    ]["end_to_end_accuracy"] == 1.0

    assert report["cases"][0][
        "verification"
    ]["repair_count"] == 2

    assert not report["matching_enabled"]

    assert report["execution"][
        "eligible_for_matching_count"
    ] == 0


# ==================================================
# 4. FAILED EXTRACTION HANDLING
# ==================================================


def test_failed_case_remains_in_denominator():

    client = make_client()

    client.chat_structured.side_effect = (
        OllamaError(
            "ollama_timeout",
            "Private upstream error details.",
        )
    )

    report = evaluate(
        make_dataset(),
        client,
    )

    assert report["execution"][
        "failed_cases"
    ] == 1

    assert report["verified"][
        "skills"
    ]["fn"] == 2

    assert report["verified"][
        "skills"
    ]["f1"] == 0.0

    assert report["verified"][
        "profile_availability_rate"
    ] == 0.0

    assert report["cases"][0][
        "error"
    ]["code"] == "ollama_timeout"

    assert (
        "Private upstream error details"
        not in json.dumps(report)
    )

    assert report["latency"][
        "median_seconds"
    ] is None


def test_successful_and_failed_cases_aggregate():

    client = make_client()

    client.chat_structured.side_effect = [
        make_profile(),
        OllamaError(
            "ollama_timeout",
            "Simulated timeout.",
        ),
    ]

    report = evaluate(
        make_two_cases(),
        client,
    )

    execution = report["execution"]

    assert execution["total_cases"] == 2

    assert execution["completed_cases"] == 1

    assert execution["failed_cases"] == 1

    assert execution["failed_case_ids"] == [
        "JD02"
    ]

    assert report["verified"][
        "skills"
    ]["recall"] == 0.5

    assert report["verified"][
        "skills"
    ]["f1"] == pytest.approx(
        2 / 3
    )

    assert client.chat_structured.call_count == 2


# ==================================================
# 5. SELECTIVE BENCHMARK EXECUTION
# ==================================================


def test_selected_case_only():

    client = make_client()

    report = evaluate(
        make_two_cases(),
        client,
        case_ids=["JD02"],
    )

    assert report["dataset_case_count"] == 2

    assert report["selected_case_ids"] == [
        "JD02"
    ]

    assert report["execution"][
        "total_cases"
    ] == 1

    client.chat_structured.assert_called_once()


def test_unknown_case_is_rejected():

    client = make_client()

    with pytest.raises(
        ValueError,
        match="Unknown benchmark cases",
    ):

        evaluate(
            make_dataset(),
            client,
            case_ids=["UNKNOWN"],
        )

    client.chat_structured.assert_not_called()


# ==================================================
# 6. REPORT PERSISTENCE
# ==================================================


def test_report_saved_without_overwriting(
    tmp_path,
):

    client = make_client()

    report = evaluate(
        make_dataset(),
        client,
    )

    path = (
        tmp_path
        / "results"
        / "report.json"
    )

    save_report(
        report,
        path,
    )

    loaded = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    assert loaded == report

    with pytest.raises(FileExistsError):

        save_report(
            report,
            path,
        )