import random

import pytest

from app.policy import RetryPolicy, backoff_seconds


def test_backoff_doubles_and_caps_without_jitter():
    p = RetryPolicy(base_delay=10, factor=2, max_delay=100, jitter=0)
    assert backoff_seconds(1, p) == 10
    assert backoff_seconds(2, p) == 20
    assert backoff_seconds(3, p) == 40
    assert backoff_seconds(4, p) == 80
    assert backoff_seconds(5, p) == 100


def test_invalid_attempt():
    with pytest.raises(ValueError):
        backoff_seconds(0)


def test_jitter_stays_within_bounds():
    p = RetryPolicy(base_delay=100, factor=2, max_delay=1000, jitter=0.2)
    rng = random.Random(42)
    for _ in range(200):
        value = backoff_seconds(1, p, rng=rng)
        assert 80 <= value <= 120
