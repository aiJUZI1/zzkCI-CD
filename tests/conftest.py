from __future__ import annotations

import random

import pytest
from helpers import FakeClock

from app.policy import RetryPolicy
from app.provider import MockProvider
from app.service import Service
from app.store import Store


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def store() -> Store:
    s = Store(":memory:")
    yield s
    s.close()


@pytest.fixture
def provider() -> MockProvider:
    return MockProvider()


@pytest.fixture
def service(store, provider, clock) -> Service:
    return Service(
        store,
        provider,
        policy=RetryPolicy(base_delay=10, factor=2, max_delay=100, jitter=0),
        clock=clock,
        rng=random.Random(0),
    )
