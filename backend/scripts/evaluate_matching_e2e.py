import argparse
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError


BASE_URL = "http://127.0.0.1:8000/api/v1"

results = []


def request(path, method="GET", payload=None):

    data = (
        json.dumps(payload).encode("utf-8")
        if payload is not None
        else None
    )

    req = Request(
        BASE_URL + path,
        data=data,
        method=method,
        headers={
            "Content-Type": "application/json",
        },
    )

    try:

        with urlopen(req, timeout=360) as response:

            return (
                response.status,
                json.load(response),
            )

    except HTTPError as exc:

        return (
            exc.code,
            json.load(exc),
        )


def check(name, condition):

    passed = bool(condition)

    results.append((name, passed))

    print(
        f"[{'PASS' if passed else 'FAIL'}] {name}"
    )

    return passed


def evaluate(job_id):

    path = f"/jobs/{job_id}"

    code, status = request(
        f"{path}/matching/status"
    )

    if not check(
        "Matching status endpoint",
        code == 200,
    ):
        return

    if not check(
        "Matching authorized",
        status.get("allowed") is True,
    ):
        print("Blocker:", status.get("blocker"))
        return

    provisional = (
        status["analysis_mode"] == "provisional"
    )

    key = status["expected_cache_key"]

    print("Analysis mode:", status["analysis_mode"])

    check(
        "Automatic matching disabled",
        status.get(
            "automatic_matching_allowed"
        ) is False,
    )

    check(
        "Valid cache key",
        isinstance(key, str) and len(key) == 64,
    )

    # Verify current review status.

    review_path = (
        f"/profiles/jobs/{job_id}/review"
    )

    before_code, before_review = request(
        review_path
    )

    if provisional:

        # Consent must not be bypassed.

        code, response = request(
            f"{path}/match",
            method="POST",
            payload={
                "expected_cache_key": key,
                "allow_provisional": False,
            },
        )

        check(
            "Provisional matching without consent blocked",
            code == 409,
        )

        code, response = request(
            f"{path}/match"
        )

        check(
            "Provisional retrieval without consent blocked",
            code == 409,
        )

    # An outdated snapshot must be rejected.

    wrong_key = (
        "0" * 64
        if key != "0" * 64
        else "1" * 64
    )

    code, response = request(
        f"{path}/match",
        method="POST",
        payload={
            "expected_cache_key": wrong_key,
            "allow_provisional": provisional,
        },
    )

    check(
        "Outdated cache key rejected",
        code == 409
        and response.get("detail", {}).get("code")
        == "profiles_changed",
    )

    # Perform an explicitly requested match.

    payload = {
        "expected_cache_key": key,
        "allow_provisional": provisional,
    }

    code, first = request(
        f"{path}/match",
        method="POST",
        payload=payload,
    )

    if not check(
        "Matching report returned",
        code == 200,
    ):
        print("Error:", first.get("detail"))
        return

    check(
        "Report belongs to the expected profiles",
        first["job_id"] == job_id
        and first["resume_id"] == status["resume_id"]
        and first["cache_key"] == key,
    )

    # Verify repeated POST requests reuse the cache.

    code, second = request(
        f"{path}/match",
        method="POST",
        payload=payload,
    )

    check(
        "Repeated request reuses cached report",
        code == 200
        and second.get("cache_hit") is True
        and first["id"] == second.get("id"),
    )

    # Verify saved report retrieval.

    consent = str(provisional).lower()

    code, saved = request(
        f"{path}/match?allow_provisional={consent}"
    )

    check(
        "Saved report retrieval",
        code == 200
        and saved.get("id") == first["id"]
        and saved.get("cache_hit") is True,
    )

    check(
        "Retrieved report remains unchanged",
        first.get("report") == saved.get("report"),
    )

    report = first["report"]

    compatibility = report["compatibility"]

    groups = report["qualifications"]["skill_groups"]

    gaps = report["skill_gaps"]["gaps"]

    if provisional:

        check(
            "Provisional report has no definitive score",
            compatibility["score"] is None,
        )

    explicit_total = (
        compatibility["required"]["total"]
        + compatibility["preferred"]["total"]
    )

    if explicit_total == 0:

        check(
            "No fabricated compatibility percentage",
            compatibility["score"] is None
            and compatibility["lower_bound"] is None
            and compatibility["upper_bound"] is None,
        )

    lower = compatibility["lower_bound"]
    upper = compatibility["upper_bound"]

    check(
        "Compatibility bounds are valid",
        (
            lower is None
            and upper is None
        )
        or (
            lower is not None
            and upper is not None
            and 0 <= lower <= upper <= 100
        ),
    )

    after_code, after_review = request(
        review_path
    )

    check(
        "Matching preserves verification and review state",
        before_code == 200
        and after_code == 200
        and before_review.get("verification_status")
        == after_review.get("verification_status")
        and before_review.get("human_review_status")
        == after_review.get("human_review_status")
        and before_review.get("profile_fingerprint")
        == after_review.get("profile_fingerprint"),
    )

    print("\nMATCHING REPORT SUMMARY")
    print("=" * 55)

    print("Report ID:", first["id"])
    print("Resume ID:", first["resume_id"])
    print("Job ID:", first["job_id"])

    print("Score:", compatibility["score"])

    print("Alignment bounds:", lower, upper)

    print("Identified skill groups:", len(groups))

    print(
        "Satisfied groups:",
        sum(
            group["status"] == "satisfied"
            for group in groups
        ),
    )

    print("Identified gaps:", len(gaps))


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--job-id",
        type=int,
        required=True,
    )

    parser.add_argument(
        "--allow-provisional",
        action="store_true",
    )

    args = parser.parse_args()

    code, status = request(
        f"/jobs/{args.job_id}/matching/status"
    )

    if (
        code == 200
        and status.get("analysis_mode") == "provisional"
        and not args.allow_provisional
    ):
        raise SystemExit(
            "Review the profile first, then explicitly "
            "provide --allow-provisional."
        )

    evaluate(args.job_id)

    passed = sum(
        result
        for _, result in results
    )

    failed = len(results) - passed

    print("\nFINAL EVALUATION")
    print("=" * 55)
    print("Checks:", len(results))
    print("Passed:", passed)
    print("Failed:", failed)

    raise SystemExit(1 if failed else 0)
