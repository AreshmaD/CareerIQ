import re

from app.services.profile_review import find_review


MATCHING_AUTHORIZATION_VERSION = "1.0"


PERMITTED_JOB_ISSUES = frozenset({
    "document_quality_review_required",
    "qualification_sections_not_identified",
    "conflicting_requirement_wording",
    "complex_skill_context",
    "unsupported_experience_wording",
})


class MatchingAuthorizationError(Exception):

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


def authorize_reviewed_profile(
    db,
    profile_type: str,
    source_id: int,
    record,
    fingerprint: str,
) -> dict:

    if profile_type not in {"resume", "job"}:
        raise MatchingAuthorizationError(
            "invalid_profile_type",
            "Unsupported profile type.",
        )

    if record.verification_status != "review_required":
        raise MatchingAuthorizationError(
            "unsupported_verification_status",
            "This profile cannot use provisional matching.",
        )

    issues = record.verification_json.get("issues")

    if not isinstance(issues, list) or not issues:
        raise MatchingAuthorizationError(
            f"{profile_type}_invalid_review_report",
            "No usable verification issues were found.",
        )

    if not all(
        isinstance(issue, dict)
        and isinstance(issue.get("code"), str)
        for issue in issues
    ):
        raise MatchingAuthorizationError(
            f"{profile_type}_invalid_review_report",
            "The verification report is invalid.",
        )

    blocked_issues = []

    # Only allow known ambiguity issues for jobs.

    if profile_type == "job":

        for issue in issues:

            if issue["code"] not in PERMITTED_JOB_ISSUES:
                blocked_issues.append(issue["code"])

        qualification_fields = (
            "skill_requirements",
            "experience_requirements",
            "education_requirements",
            "certification_requirements",
            "other_qualifications",
        )

        if not any(
            record.profile_json.get(field)
            for field in qualification_fields
        ):
            blocked_issues.append("no_retained_qualifications")

        codes = {issue["code"] for issue in issues}

        # A generic quality warning alone is
        # insufficient for provisional authorization.

        if codes == {"document_quality_review_required"}:
            blocked_issues.append("unresolved_document_quality")

    # For resumes, permit only unsupported
    # employment highlights already filtered
    # by our resume verifier.

    else:

        for issue in issues:

            path = issue.get("path", "")

            permitted = (
                issue["code"] == "claim_not_supported"
                and isinstance(path, str)
                and re.fullmatch(
                    r"work_experience\[\d+\]\.highlights\[\d+\]",
                    path,
                ) is not None
            )

            if not permitted:
                blocked_issues.append(issue["code"])

        retained = record.verification_json.get(
            "retained_items",
            0,
        )

        if type(retained) is not int or retained <= 0:
            blocked_issues.append("no_retained_resume_items")

    if blocked_issues:

        codes = ", ".join(
            sorted(set(blocked_issues))
        )

        raise MatchingAuthorizationError(
            f"{profile_type}_blocking_review_issues",
            f"Provisional matching is blocked: {codes}.",
        )

    # Review acknowledgement must belong
    # to this exact profile snapshot.

    review = find_review(
        db,
        profile_type,
        source_id,
        fingerprint,
    )

    if review is None:

        raise MatchingAuthorizationError(
            f"{profile_type}_review_pending",
            "Acknowledge the current profile review first.",
        )

    if (
        review.profile_id != record.id
        or review.verification_status != "review_required"
    ):

        raise MatchingAuthorizationError(
            f"{profile_type}_review_invalid",
            "The acknowledgement does not match this profile.",
        )

    return {
        "profile_type": profile_type,
        "source_id": source_id,
        "review_id": review.id,
        "verification_status": record.verification_status,
        "issue_codes": sorted({
            issue["code"]
            for issue in issues
        }),
    }