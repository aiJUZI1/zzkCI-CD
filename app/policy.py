from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class RetryPolicy:
    max_retries: int = 3
    base_delay: float = 30.0
    factor: float = 2.0
    max_delay: float = 3600.0
    jitter: float = 0.2


def backoff_seconds(
    attempt: int,
    policy: RetryPolicy | None = None,
    rng: random.Random | None = None,
) -> float:
    """Delay before the next retry. `attempt` is 1-based (1 = first retry)."""
    policy = policy or RetryPolicy()
    if attempt < 1:
        raise ValueError("attempt must be >= 1")
    raw = min(policy.max_delay, policy.base_delay * policy.factor ** (attempt - 1))
    r = rng or random
    return raw * (1 + r.uniform(-policy.jitter, policy.jitter))
