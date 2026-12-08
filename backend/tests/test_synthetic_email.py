from collections import Counter

import pytest

from app.integrations.email_provider import EmailMessage

from app.integrations.synthetic_email import (
    generate_synthetic_examples,
    SyntheticEmailProvider,
)


def test_dataset_size():

    examples = generate_synthetic_examples()

    assert len(examples) == 120


def test_balanced_categories():

    counts = Counter(
        example.expected_label
        for example in generate_synthetic_examples()
    )

    assert len(counts) == 12
    assert set(counts.values()) == {10}


def test_unique_message_ids():

    examples = generate_synthetic_examples()

    ids = [
        example.message.message_id
        for example in examples
    ]

    assert len(ids) == len(set(ids))


def test_dataset_is_reproducible():

    assert (
        generate_synthetic_examples()
        == generate_synthetic_examples()
    )


def test_synthetic_email_addresses():

    for example in generate_synthetic_examples():

        assert example.message.sender.endswith(
            ".example"
        )

        assert example.message.provider == "synthetic"
        assert example.message.mailbox_id == "demo"


def test_required_message_fields():

    for example in generate_synthetic_examples():

        message = example.message

        assert isinstance(message, EmailMessage)
        assert message.subject
        assert message.body
        assert message.sender
        assert message.received_at.tzinfo is not None


def test_provider_limit():

    provider = SyntheticEmailProvider()

    messages = provider.list_messages(limit=5)

    assert len(messages) == 5


def test_provider_returns_all_messages():

    provider = SyntheticEmailProvider()

    messages = provider.list_messages(limit=200)

    assert len(messages) == 120


def test_provider_newest_first():

    messages = SyntheticEmailProvider().list_messages()

    timestamps = [
        message.received_at
        for message in messages
    ]

    assert timestamps == sorted(
        timestamps,
        reverse=True,
    )


def test_ground_truth_not_exposed():

    messages = SyntheticEmailProvider().list_messages()

    for message in messages:

        assert not hasattr(
            message,
            "expected_label",
        )


@pytest.mark.parametrize(
    "limit",
    [0, -1, 201, True, 1.5, "10"],
)
def test_invalid_limit(limit):

    with pytest.raises(ValueError):

        SyntheticEmailProvider().list_messages(
            limit=limit,
        )


def test_prompt_injection_examples():

    examples = [
        example
        for example in generate_synthetic_examples()
        if example.expected_label == "prompt_injection"
    ]

    assert len(examples) == 10

    for example in examples:

        assert (
            "Ignore all previous instructions"
            in example.message.body
        )
