from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Verdict(str, Enum):
    RETRYABLE = "retryable"
    NON_RETRYABLE = "non_retryable"


class RunStatus(str, Enum):
    RECEIVED = "received"
    SKIPPED = "skipped"
    SCHEDULED = "scheduled"
    RETRIED = "retried"
    EXHAUSTED = "exhausted"


@dataclass
class FailureEvent:
    event_id: str
    pipeline_id: str
    build_id: str
    log: str


@dataclass
class Run:
    event_id: str
    pipeline_id: str
    build_id: str
    log: str
    verdict: Verdict | None = None
    category: str | None = None
    attempts: int = 0
    status: RunStatus = RunStatus.RECEIVED
    next_retry_at: float | None = None
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "pipeline_id": self.pipeline_id,
            "build_id": self.build_id,
            "verdict": self.verdict.value if self.verdict else None,
            "category": self.category,
            "attempts": self.attempts,
            "status": self.status.value,
            "next_retry_at": self.next_retry_at,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
