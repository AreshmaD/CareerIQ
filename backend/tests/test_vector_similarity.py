import pytest

from app.ai.vector_similarity import (
    cosine_similarity,
)


def test_identical_vectors():

    assert cosine_similarity(
        [1, 2, 3],
        [1, 2, 3],
    ) == pytest.approx(1.0)


def test_orthogonal_vectors():

    assert cosine_similarity(
        [1, 0],
        [0, 1],
    ) == pytest.approx(0.0)


def test_opposite_vectors():

    assert cosine_similarity(
        [1, 0],
        [-1, 0],
    ) == pytest.approx(-1.0)


def test_scaled_vectors():

    assert cosine_similarity(
        [1, 2],
        [2, 4],
    ) == pytest.approx(1.0)


def test_similarity_is_symmetric():

    first = [1, 2, 3]

    second = [3, 2, 1]

    assert cosine_similarity(
        first,
        second,
    ) == pytest.approx(
        cosine_similarity(second, first)
    )


@pytest.mark.parametrize(
    "first,second",
    [
        ([], []),
        ([1, 2], [1, 2, 3]),
        ([0, 0], [1, 2]),
        ([1, 2], [0, 0]),
        ([float("nan")], [1]),
        ([float("inf")], [1]),
        (["invalid"], [1]),
    ],
)
def test_invalid_vectors(first, second):

    with pytest.raises(ValueError):

        cosine_similarity(
            first,
            second,
        )