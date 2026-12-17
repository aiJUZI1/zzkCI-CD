from __future__ import annotations

from typing import Protocol


class CIProvider(Protocol):
    def retry(self, pipeline_id: str, build_id: str) -> bool: ...


class MockProvider:
    """In-memory provider for tests and demos.

    `results` is consumed in order; missing entries default to success.
    """

    def __init__(self, results: list[bool] | None = None) -> None:
        self.results = list(results or [])
        self.calls: list[tuple[str, str]] = []

    def retry(self, pipeline_id: str, build_id: str) -> bool:
        self.calls.append((pipeline_id, build_id))
        return self.results.pop(0) if self.results else True
