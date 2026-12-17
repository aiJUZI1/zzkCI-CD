import random

import pytest
from helpers import FakeClock

from app.models import FailureEvent, Verdict
from app.policy import RetryPolicy
from app.provider import MockProvider
from app.service import Service
from app.store import Store
from app.worker import run_forever


def _event(event_id: str = "e1", log: str = "runner lost connection") -> FailureEvent:
    return FailureEvent(
        event_id=event_id, pipeline_id="p1", build_id="b1", log=log
    )


def test_retryable_is_scheduled(service: Service, clock: FakeClock):
    run = service.handle_failure(_event())
    assert run.verdict == Verdict.RETRYABLE
    assert run.status.value == "scheduled"
    assert run.attempts == 0
    assert run.next_retry_at == clock.now + 10


def test_non_retryable_is_skipped(service: Service, provider: MockProvider):
    run = service.handle_failure(_event(log="401 unauthorized"))
    assert run.verdict == Verdict.NON_RETRYABLE
    assert run.status.value == "skipped"
    assert provider.calls == []


def test_duplicate_event_is_idempotent(service: Service, provider: MockProvider):
    first = service.handle_failure(_event())
    second = service.handle_failure(_event())
    assert first.event_id == second.event_id
    assert service.store.get("e1").attempts == 0
    assert provider.calls == []


def test_retry_success_after_backoff(service: Service, clock: FakeClock, provider: MockProvider):
    service.handle_failure(_event())
    assert service.process_due() == []
    clock.advance(10)
    processed = service.process_due()
    assert len(processed) == 1
    run = processed[0]
    assert run.status.value == "retried"
    assert run.attempts == 1
    assert provider.calls == [("p1", "b1")]


def test_retry_failure_exhausts_after_max_attempts(
    store: Store, clock: FakeClock, provider: MockProvider
):
    failing = MockProvider([False, False, False])
    svc = Service(
        store,
        failing,
        policy=RetryPolicy(base_delay=10, factor=2, max_delay=100, jitter=0),
        clock=clock,
        rng=random.Random(0),
    )
    svc.handle_failure(_event())
    clock.advance(10)
    run = svc.process_due()[0]
    assert run.attempts == 1
    assert run.status.value == "scheduled"
    assert run.next_retry_at == clock.now + 20
    clock.advance(20)
    run = svc.process_due()[0]
    assert run.attempts == 2
    assert run.status.value == "scheduled"
    assert run.next_retry_at == clock.now + 40
    clock.advance(40)
    run = svc.process_due()[0]
    assert run.attempts == 3
    assert run.status.value == "exhausted"
    assert run.next_retry_at is None
    assert len(failing.calls) == 3


def test_explicit_now_overrides_clock(service: Service, clock: FakeClock):
    service.handle_failure(_event())
    assert service.process_due(clock.now - 100) == []
    assert len(service.process_due(clock.now + 100)) == 1


def test_tick_alias(service: Service, clock: FakeClock):
    service.handle_failure(_event())
    clock.advance(10)
    assert service.tick()[0].status.value == "retried"


def test_run_forever_processes_due_and_sleeps(service: Service, clock: FakeClock, monkeypatch):
    service.handle_failure(_event())
    clock.advance(10)
    sleeps: list[float] = []

    def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        raise KeyboardInterrupt

    monkeypatch.setattr("app.worker.time.sleep", fake_sleep)
    with pytest.raises(KeyboardInterrupt):
        run_forever(service, interval=0.5)
    assert sleeps == [0.5]
    assert service.store.get("e1").status.value == "retried"
