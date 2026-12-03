import argparse
import hashlib
import json
import sys

from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from app.ai.config import (
    get_job_description_config,
)

from app.ai.ollama_client import (
    OllamaClient,
    OllamaError,
)

from app.ai.job_description_parser import (
    JobDescriptionParsingError,
)

from app.ai.job_description_pipeline import (
    analyze_job_description,
)

from app.ai.job_description_metrics import (
    JOB_DESCRIPTION_METRICS_VERSION,
    evaluate_profile,
    aggregate_evaluations,
)

from app.services.job_description_preprocessing import (
    JobDescriptionPreprocessingError,
)

from app.services.job_profile_cache import (
    get_job_profile_versions,
)


JOB_DESCRIPTION_BENCHMARK_VERSION = "1.0"


# ==================================================
# 1. BENCHMARK DATASET LOADING
# ==================================================


def load_dataset(path: Path) -> tuple[dict, str]:

    raw_bytes = path.read_bytes()

    dataset_hash = hashlib.sha256(
        raw_bytes
    ).hexdigest()

    dataset = json.loads(raw_bytes)

    if not isinstance(dataset, dict):

        raise ValueError(
            "Benchmark dataset must be a JSON object."
        )

    cases = dataset.get("cases")

    if not isinstance(cases, list) or not cases:

        raise ValueError(
            "Benchmark dataset must contain cases."
        )

    seen_ids = set()

    required_fields = {
        "skill_requirements",
        "experience_requirements",
        "education_requirements",
        "excluded_skills",
        "review_required",
    }

    for case in cases:

        case_id = case["id"]

        if case_id in seen_ids:

            raise ValueError(
                f"Duplicate benchmark case: {case_id}"
            )

        seen_ids.add(case_id)

        if not case["source"].strip():

            raise ValueError(
                f"Empty source in case: {case_id}"
            )

        if case["source_format"] not in {
            "text",
            "html",
        }:

            raise ValueError(
                f"Invalid source format: {case_id}"
            )

        expected = case["expected"]

        if not required_fields.issubset(expected):

            raise ValueError(
                f"Missing expected fields: {case_id}"
            )

        if not isinstance(
            expected["review_required"],
            bool,
        ):

            raise ValueError(
                f"Invalid review label: {case_id}"
            )

        for field in required_fields - {
            "review_required"
        }:

            if not isinstance(expected[field], list):

                raise ValueError(
                    f"Invalid expected field: "
                    f"{case_id}.{field}"
                )

    return dataset, dataset_hash


# ==================================================
# 2. VERIFICATION DIAGNOSTICS
# ==================================================


def build_verification_details(result) -> dict:

    verification = result.verification

    return {
        "status": verification.status,

        "document_quality": (
            result.prepared.quality.status
        ),

        "document_quality_warnings": list(
            result.prepared.quality.warnings
        ),

        "section_count": len(
            result.prepared.sections
        ),

        "checked_items": (
            verification.checked_items
        ),

        "retained_items": (
            verification.retained_items
        ),

        "excluded_items": (
            verification.excluded_items
        ),

        "retention_rate": (
            verification.retention_rate
        ),

        "qualification_count": (
            verification.qualification_count
        ),

        "passes_verification_gate": (
            verification.passes_verification_gate
        ),

        "requires_review": (
            result.requires_review
        ),

        "eligible_for_matching": (
            result.eligible_for_matching
        ),

        "repair_count": len(
            verification.repairs
        ),

        "repairs": [
            asdict(repair)
            for repair in verification.repairs
        ],

        "issues": [
            asdict(issue)
            for issue in verification.issues
        ],
    }


# ==================================================
# 3. RUN ONE BENCHMARK CASE
# ==================================================


def run_case(
    case: dict,
    client: OllamaClient,
) -> dict:

    start = perf_counter()

    try:

        result = analyze_job_description(
            case["source"],
            source_format=case["source_format"],
            client=client,
        )

    except (
        OllamaError,
        JobDescriptionParsingError,
        JobDescriptionPreprocessingError,
    ) as error:

        elapsed = perf_counter() - start

        # Failed cases remain in the denominator.
        # Do not expose upstream error messages.

        return {
            "id": case["id"],

            "name": case["name"],

            "category": case["category"],

            "status": "failed",

            "error": {
                "type": type(error).__name__,
                "code": error.code,
            },

            "latency_seconds": elapsed,

            "raw_profile": None,

            "verified_profile": None,

            "raw_evaluation": evaluate_profile(
                case["expected"],
                None,
            ),

            "verified_evaluation": evaluate_profile(
                case["expected"],
                None,
            ),

            "verification": None,
        }

    elapsed = perf_counter() - start

    raw_evaluation = evaluate_profile(
        case["expected"],
        result.raw_profile,
    )

    verified_evaluation = evaluate_profile(
        case["expected"],
        result.verified_profile,
        requires_review=result.requires_review,
    )

    return {
        "id": case["id"],

        "name": case["name"],

        "category": case["category"],

        "status": "completed",

        "error": None,

        "latency_seconds": elapsed,

        "raw_profile": (
            result.raw_profile.model_dump(
                mode="json"
            )
        ),

        "verified_profile": (
            result.verified_profile.model_dump(
                mode="json"
            )
        ),

        "raw_evaluation": raw_evaluation,

        "verified_evaluation": verified_evaluation,

        "verification": (
            build_verification_details(result)
        ),
    }


# ==================================================
# 4. LATENCY STATISTICS
# ==================================================


def summarize_latency(
    results: list[dict],
) -> dict:

    all_times = [
        item["latency_seconds"]
        for item in results
    ]

    successful_times = [
        item["latency_seconds"]
        for item in results
        if item["status"] == "completed"
    ]

    return {
        "total_attempt_seconds": sum(
            all_times
        ),

        "successful_cases": len(
            successful_times
        ),

        "mean_seconds": (
            mean(successful_times)
            if successful_times
            else None
        ),

        "median_seconds": (
            median(successful_times)
            if successful_times
            else None
        ),

        "minimum_seconds": (
            min(successful_times)
            if successful_times
            else None
        ),

        "maximum_seconds": (
            max(successful_times)
            if successful_times
            else None
        ),
    }


# ==================================================
# 5. RAW VERSUS VERIFIED IMPROVEMENT
# ==================================================


def metric_delta(
    raw: float | None,
    verified: float | None,
) -> float | None:

    if raw is None or verified is None:

        return None

    return verified - raw


def compare_summaries(
    raw: dict,
    verified: dict,
) -> dict:

    comparison = {}

    for field in (
        "skills",
        "groups",
        "fully_correct_groups",
        "experience",
        "education",
    ):

        comparison[field] = {
            metric: metric_delta(
                raw[field][metric],
                verified[field][metric],
            )

            for metric in (
                "precision",
                "recall",
                "f1",
            )
        }

    for field in (
        "classification",
        "relationship",
    ):

        comparison[field] = {
            metric: metric_delta(
                raw[field][metric],
                verified[field][metric],
            )

            for metric in (
                "matched_accuracy",
                "end_to_end_accuracy",
            )
        }

    comparison["excluded_skill_violations"] = (
        verified["excluded_skill_violations"]
        - raw["excluded_skill_violations"]
    )

    return comparison


# ==================================================
# 6. RUN COMPLETE BENCHMARK
# ==================================================


def run_benchmark(
    dataset: dict,
    dataset_hash: str,
    client: OllamaClient,
    case_ids: list[str] | None = None,
    verbose: bool = False,
) -> dict:

    cases = dataset["cases"]

    if case_ids is not None:

        requested = set(case_ids)

        available = {
            case["id"]
            for case in cases
        }

        unknown = requested - available

        if unknown:

            raise ValueError(
                f"Unknown benchmark cases: "
                f"{sorted(unknown)}"
            )

        cases = [
            case
            for case in cases
            if case["id"] in requested
        ]

    if not cases:

        raise ValueError(
            "No benchmark cases selected."
        )

    started_at = datetime.now(timezone.utc)

    start = perf_counter()

    results = []

    for index, case in enumerate(
        cases,
        start=1,
    ):

        if verbose:

            print(
                f"[{index}/{len(cases)}] "
                f"{case['id']} - {case['name']}",
                file=sys.stderr,
                flush=True,
            )

        result = run_case(
            case,
            client,
        )

        results.append(result)

        if verbose:

            print(
                f"  {result['status']} | "
                f"{result['latency_seconds']:.3f}s",
                file=sys.stderr,
                flush=True,
            )

    raw = aggregate_evaluations([
        item["raw_evaluation"]
        for item in results
    ])

    verified = aggregate_evaluations([
        item["verified_evaluation"]
        for item in results
    ])

    completed = [
        item
        for item in results
        if item["status"] == "completed"
    ]

    failed = [
        item
        for item in results
        if item["status"] == "failed"
    ]

    return {
        "benchmark_runner_version": (
            JOB_DESCRIPTION_BENCHMARK_VERSION
        ),

        "metrics_version": (
            JOB_DESCRIPTION_METRICS_VERSION
        ),

        "dataset_version": (
            dataset["benchmark_version"]
        ),

        "dataset_type": (
            dataset["dataset_type"]
        ),

        "dataset_sha256": dataset_hash,

        "dataset_case_count": len(
            dataset["cases"]
        ),

        "selected_case_ids": [
            case["id"]
            for case in cases
        ],

        "started_at": started_at.isoformat(),

        "finished_at": (
            datetime.now(timezone.utc).isoformat()
        ),

        "model_config": asdict(
            client.config
        ),

        "pipeline_versions": (
            get_job_profile_versions()
        ),

        "cache_used": False,

        "matching_enabled": False,

        "execution": {
            "total_cases": len(cases),

            "completed_cases": len(completed),

            "failed_cases": len(failed),

            "failed_case_ids": [
                item["id"]
                for item in failed
            ],

            "eligible_for_matching_count": sum(
                item["verification"][
                    "eligible_for_matching"
                ]
                for item in completed
            ),
        },

        "raw": raw,

        "verified": verified,

        "improvement": compare_summaries(
            raw,
            verified,
        ),

        "latency": summarize_latency(
            results
        ),

        "total_runtime_seconds": (
            perf_counter() - start
        ),

        "cases": results,
    }


# ==================================================
# 7. SAVE BENCHMARK REPORT
# ==================================================


def save_report(
    report: dict,
    output_path: Path,
) -> None:

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Exclusive creation prevents accidental
    # overwriting of an existing benchmark report.

    with output_path.open(
        "x",
        encoding="utf-8",
    ) as file:

        json.dump(
            report,
            file,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )

        file.write("\n")


# ==================================================
# 8. COMMAND-LINE INTERFACE
# ==================================================


def main(argv=None) -> int:

    parser = argparse.ArgumentParser(
        description=(
            "Evaluate CareerIQ job description "
            "intelligence."
        )
    )

    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path(
            "evaluations/"
            "job_description_benchmark_v1.json"
        ),
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=None,
    )

    parser.add_argument(
        "--model",
        default=None,
    )

    parser.add_argument(
        "--case",
        action="append",
        default=None,
        help="Run only the specified case ID.",
    )

    args = parser.parse_args(argv)

    dataset, dataset_hash = load_dataset(
        args.dataset
    )

    config = get_job_description_config()

    if args.model is not None:

        config = replace(
            config,
            model=args.model,
        )

    client = OllamaClient(
        config=config
    )

    report = run_benchmark(
        dataset=dataset,
        dataset_hash=dataset_hash,
        client=client,
        case_ids=args.case,
        verbose=True,
    )

    output_path = args.output

    if output_path is None:

        timestamp = datetime.now(
            timezone.utc
        ).strftime(
            "%Y%m%dT%H%M%S%fZ"
        )

        output_path = Path(
            "evaluations/results/"
            f"job_description_{timestamp}.json"
        )

    save_report(
        report,
        output_path,
    )

    summary = {
        "report_path": str(output_path),

        "execution": report["execution"],

        "raw": report["raw"],

        "verified": report["verified"],

        "improvement": report["improvement"],

        "latency": report["latency"],
    }

    print(
        json.dumps(
            summary,
            indent=2,
        )
    )

    # Signal incomplete benchmark execution
    # while preserving the diagnostic report.

    return (
        1
        if report["execution"]["failed_cases"]
        else 0
    )


if __name__ == "__main__":

    raise SystemExit(main())