import math

from typing import Sequence


def cosine_similarity(
    vector_a: Sequence[float],
    vector_b: Sequence[float],
) -> float:

    if not vector_a or not vector_b:

        raise ValueError(
            "Vectors cannot be empty."
        )

    if len(vector_a) != len(vector_b):

        raise ValueError(
            "Vectors must have the same dimensions."
        )

    for vector in (vector_a, vector_b):

        if not all(
            type(value) in (int, float)
            and math.isfinite(value)
            for value in vector
        ):

            raise ValueError(
                "Vectors must contain finite numbers."
            )

    norm_a = math.hypot(*vector_a)

    norm_b = math.hypot(*vector_b)

    if norm_a == 0 or norm_b == 0:

        raise ValueError(
            "Cosine similarity is undefined "
            "for zero vectors."
        )

    if not (
        math.isfinite(norm_a)
        and math.isfinite(norm_b)
    ):

        raise ValueError(
            "Vector norm is not finite."
        )

    similarity = math.fsum(
        (a / norm_a) * (b / norm_b)
        for a, b in zip(vector_a, vector_b)
    )

    # Protect against floating-point rounding.

    return max(
        -1.0,
        min(1.0, similarity),
    )