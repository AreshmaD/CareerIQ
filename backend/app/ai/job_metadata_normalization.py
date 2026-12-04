from app.ai.job_description_schemas import (
    JobDescriptionProfile,
)

from app.ai.job_description_verifier import (
    VerificationNotice,
)


OPTIONAL_METADATA_FIELDS = (
    "location",
    "employment_type",
    "work_arrangement",
)


def normalize_metadata_nulls(
    profile: JobDescriptionProfile,
) -> tuple[
    JobDescriptionProfile,
    tuple[VerificationNotice, ...],
]:

    data = profile.model_dump(
        mode="python"
    )

    repairs = []

    for field in OPTIONAL_METADATA_FIELDS:

        metadata = data[field]

        # Correct JSON null requires no repair.

        if metadata is None:
            continue

        # Normalize only the explicit double-null
        # placeholder representation.

        if (
            metadata["value"] == "null"
            and metadata["evidence"] == "null"
        ):

            data[field] = None

            repairs.append(
                VerificationNotice(
                    path=f"raw_profile.{field}",

                    code="metadata_null_normalized",

                    message=(
                        "Converted a double-null string "
                        "placeholder into JSON null."
                    ),
                )
            )

    if not repairs:

        return profile, ()

    normalized_profile = (
        JobDescriptionProfile.model_validate(
            data
        )
    )

    return normalized_profile, tuple(repairs)