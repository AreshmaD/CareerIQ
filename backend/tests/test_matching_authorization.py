from types import SimpleNamespace

import pytest

from app.services import matching_authorization as policy


def make_job(issues=None):

    return SimpleNamespace(
        id=20,
        verification_status="review_required",

        verification_json={
            "issues": (
                issues
                if issues is not None
                else [
                    {
                        "code":
                            "qualification_sections_not_identified",
                    }
                ]
            ),
        },

        profile_json={
            "skill_requirements": [
                {"skills": ["Python"]}
            ],
        },
    )


@pytest.fixture
def acknowledged(monkeypatch):

    review = SimpleNamespace(
        id=1,
        profile_id=20,
        verification_status="review_required",
    )

    monkeypatch.setattr(
        policy,
        "find_review",
        lambda *args: review,
    )

    return review


def authorize(record, profile_type="job"):

    return policy.authorize_reviewed_profile(
        db=None,
        profile_type=profile_type,
        source_id=101,
        record=record,
        fingerprint="a" * 64,
    )


def test_reviewed_job_allowed(acknowledged):

    result = authorize(make_job())

    assert result["review_id"] == 1

    assert result["verification_status"] == (
        "review_required"
    )


def test_pending_review_blocked(monkeypatch):

    monkeypatch.setattr(
        policy,
        "find_review",
        lambda *args: None,
    )

    with pytest.raises(
        policy.MatchingAuthorizationError
    ) as exc:

        authorize(make_job())

    assert exc.value.code == "job_review_pending"


@pytest.mark.parametrize(
    "code",
    [
        "suspicious_instructions",
        "evidence_not_found",
        "claim_not_supported",
        "incomplete_skill_group",
        "unknown_issue",
    ],
)
def test_blocking_job_issues(
    acknowledged,
    code,
):

    job = make_job([
        {"code": code}
    ])

    with pytest.raises(
        policy.MatchingAuthorizationError
    ) as exc:

        authorize(job)

    assert exc.value.code == (
        "job_blocking_review_issues"
    )


def test_generic_quality_issue_alone_blocked(
    acknowledged,
):

    job = make_job([
        {
            "code":
                "document_quality_review_required",
        }
    ])

    with pytest.raises(
        policy.MatchingAuthorizationError
    ):

        authorize(job)


def test_missing_qualifications_blocked(
    acknowledged,
):

    job = make_job()

    job.profile_json = {}

    with pytest.raises(
        policy.MatchingAuthorizationError
    ):

        authorize(job)


def test_invalid_acknowledgement_blocked(
    acknowledged,
):

    acknowledged.profile_id = 999

    with pytest.raises(
        policy.MatchingAuthorizationError
    ) as exc:

        authorize(make_job())

    assert exc.value.code == "job_review_invalid"


def test_reviewed_resume_highlight_issue_allowed(
    acknowledged,
):

    resume = SimpleNamespace(
        id=20,
        verification_status="review_required",

        verification_json={
            "retained_items": 22,

            "issues": [
                {
                    "code": "claim_not_supported",
                    "path": (
                        "work_experience[0].highlights[1]"
                    ),
                }
            ],
        },
    )

    result = authorize(
        resume,
        profile_type="resume",
    )

    assert result["profile_type"] == "resume"


def test_unsupported_employer_blocks_resume(
    acknowledged,
):

    resume = SimpleNamespace(
        id=20,
        verification_status="review_required",

        verification_json={
            "retained_items": 22,

            "issues": [
                {
                    "code": "claim_not_supported",
                    "path": "work_experience[0].company",
                }
            ],
        },
    )

    with pytest.raises(
        policy.MatchingAuthorizationError
    ) as exc:

        authorize(
            resume,
            profile_type="resume",
        )

    assert exc.value.code == (
        "resume_blocking_review_issues"
    )