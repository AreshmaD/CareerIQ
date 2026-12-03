from dataclasses import dataclass

from app.ai.ollama_client import OllamaClient

from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.ai.job_description_parser import (
    parse_prepared_job_description,
)

from app.ai.job_description_validation import (
    FinalJobDescriptionVerificationResult,
    verify_job_description,
)

from app.ai.job_skill_group_repair import (
    repair_split_skill_groups,
)

from app.ai.job_qualification_deduplication import (
    deduplicate_technical_experience,
)

from app.services.job_description_preprocessing import (
    PreparedJobDescription,
    SourceFormat,
    prepare_job_description,
)


JOB_DESCRIPTION_PIPELINE_VERSION = "1.2"


@dataclass(frozen=True)
class JobDescriptionAnalysisResult:

    prepared: PreparedJobDescription

    raw_profile: JobDescriptionProfile

    verification: FinalJobDescriptionVerificationResult

    pipeline_version: str = (
        JOB_DESCRIPTION_PIPELINE_VERSION
    )

    @property
    def verified_profile(
        self,
    ) -> JobDescriptionProfile:

        return self.verification.profile

    @property
    def requires_review(self) -> bool:

        return (
            self.verification.status
            == "review_required"
        )

    @property
    def eligible_for_matching(self) -> bool:

        return (
            self.verification.eligible_for_matching
        )


def analyze_prepared_job_description(
    prepared: PreparedJobDescription,
    client: OllamaClient | None = None,
) -> JobDescriptionAnalysisResult:

    raw_profile = (
        parse_prepared_job_description(
            prepared,
            client=client,
        )
    )

    # Stage 1: Existing deterministic verification.

    verification = verify_job_description(
        raw_profile,
        prepared,
        matching_enabled=False,
    )

    # Stage 2: Reconstruct split skill groups.

    verification = repair_split_skill_groups(
        verification,
        prepared,
    )

    # Stage 3: Remove redundant experience records.

    verification = deduplicate_technical_experience(
        verification,
        prepared,
    )

    return JobDescriptionAnalysisResult(
        prepared=prepared,
        raw_profile=raw_profile,
        verification=verification,
    )


def analyze_job_description(
    raw_text: str,
    source_format: SourceFormat = "text",
    client: OllamaClient | None = None,
) -> JobDescriptionAnalysisResult:

    prepared = prepare_job_description(
        raw_text,
        source_format=source_format,
    )

    return analyze_prepared_job_description(
        prepared,
        client=client,
    )