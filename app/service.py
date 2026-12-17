from __future__ import annotations

import random
import time
from collections.abc import Callable

from .classifier import classify
from .models import FailureEvent, Run, RunStatus, Verdict
from .policy import RetryPolicy, backoff_seconds
from .provider import CIProvider
from .store import Store


class Service:
    def __init__(
        self,
        store: Store,
        provider: CIProvider,
        policy: RetryPolicy | None = None,
        clock: Callable[[], float] = time.time,
        rng: random.Random | None = None,
    ) -> None:
        self.store = store
        self.provider = provider
        self.policy = policy or RetryPolicy()
        self.clock = clock
        self.rng = rng

    def handle_failure(self, event: FailureEvent) -> Run:
        now = self.clock()
        run = Run(
            event_id=event.event_id,
            pipeline_id=event.pipeline_id,
            build_id=event.build_id,
            log=event.log,
            created_at=now,
            updated_at=now,
        )
        if not self.store.insert_ignore(run):
            existing = self.store.get(event.event_id)
            assert existing is not None
            return existing

        verdict, category = classify(event.log)
        run.verdict = verdict
        run.category = category
        if verdict == Verdict.NON_RETRYABLE:
            run.status = RunStatus.SKIPPED
        else:
            run.status = RunStatus.SCHEDULED
            run.next_retry_at = now + backoff_seconds(1, self.policy, self.rng)
        self.store.update(run)
        return run

    def process_due(self, now: float | None = None) -> list[Run]:
        now = self.clock() if now is None else now
        processed: list[Run] = []
        for run in self.store.due(now):
            ok = self.provider.retry(run.pipeline_id, run.build_id)
            run.attempts += 1
            run.updated_at = now
            if ok:
                run.status = RunStatus.RETRIED
                run.next_retry_at = None
            elif run.attempts >= self.policy.max_retries:
                run.status = RunStatus.EXHAUSTED
                run.next_retry_at = None
            else:
                run.next_retry_at = now + backoff_seconds(
                    run.attempts + 1, self.policy, self.rng
                )
            self.store.update(run)
            processed.append(run)
        return processed

    def tick(self, now: float | None = None) -> list[Run]:
        return self.process_due(now)
