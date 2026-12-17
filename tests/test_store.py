from app.models import Run, RunStatus
from app.store import Store


def _run(event_id: str, status: RunStatus, next_retry_at: float | None = None) -> Run:
    return Run(
        event_id=event_id,
        pipeline_id="p1",
        build_id="b1",
        log="log",
        status=status,
        next_retry_at=next_retry_at,
        created_at=1.0,
        updated_at=1.0,
    )


def test_insert_ignore_duplicate(store: Store):
    run = _run("e1", RunStatus.SCHEDULED, 10.0)
    assert store.insert_ignore(run) is True
    assert store.insert_ignore(run) is False
    assert len(store.list_runs()) == 1


def test_due_filters_status_and_time(store: Store):
    store.insert_ignore(_run("scheduled-due", RunStatus.SCHEDULED, 5.0))
    store.insert_ignore(_run("scheduled-future", RunStatus.SCHEDULED, 50.0))
    store.insert_ignore(_run("skipped", RunStatus.SKIPPED, 5.0))
    assert [r.event_id for r in store.due(10.0)] == ["scheduled-due"]
    assert [r.event_id for r in store.due(100.0)] == [
        "scheduled-due",
        "scheduled-future",
    ]


def test_update_and_get(store: Store):
    run = _run("e1", RunStatus.SCHEDULED, 10.0)
    store.insert_ignore(run)
    run.attempts = 2
    run.status = RunStatus.RETRIED
    store.update(run)
    got = store.get("e1")
    assert got is not None
    assert got.attempts == 2
    assert got.status == RunStatus.RETRIED
    assert store.get("missing") is None


def test_list_runs_newest_first_and_limit(store: Store):
    for i in range(5):
        r = _run(f"e{i}", RunStatus.SCHEDULED, 10.0)
        r.created_at = float(i)
        store.insert_ignore(r)
    assert [r.event_id for r in store.list_runs(limit=3)] == ["e4", "e3", "e2"]
