from fastapi.testclient import TestClient
from helpers import FakeClock

from app.main import create_app
from app.policy import RetryPolicy
from app.provider import MockProvider


def _client(provider=None, clock=None, policy=None) -> TestClient:
    app = create_app(
        db_path=":memory:",
        provider=provider or MockProvider(),
        policy=policy or RetryPolicy(base_delay=10, factor=2, max_delay=100, jitter=0),
        clock=clock or FakeClock(),
    )
    return TestClient(app)


def _payload(event_id: str = "e1", log: str = "runner lost connection") -> dict:
    return {
        "event_id": event_id,
        "pipeline_id": "p1",
        "build_id": "b1",
        "status": "FAILED",
        "log": log,
    }


def test_health():
    assert _client().get("/health").json() == {"ok": True}


def test_webhook_scheduled_and_idempotent():
    client = _client()
    r = client.post("/webhook/ci-failed", json=_payload())
    assert r.status_code == 202
    assert r.json()["status"] == "scheduled"
    r2 = client.post("/webhook/ci-failed", json=_payload())
    assert r2.json()["attempts"] == 0
    assert len(client.get("/api/runs").json()) == 1


def test_webhook_non_retryable_is_skipped():
    client = _client()
    r = client.post("/webhook/ci-failed", json=_payload(log="401 Unauthorized"))
    assert r.status_code == 202
    assert r.json()["status"] == "skipped"


def test_tick_retries_after_delay():
    clock = FakeClock()
    provider = MockProvider([True])
    client = _client(provider=provider, clock=clock)
    client.post("/webhook/ci-failed", json=_payload())
    clock.advance(10)
    r = client.post("/internal/tick")
    assert r.status_code == 200
    assert r.json()[0]["status"] == "retried"
    assert provider.calls == [("p1", "b1")]
    assert client.get("/api/runs/e1").json()["attempts"] == 1


def test_get_unknown_run_404():
    r = _client().get("/api/runs/missing")
    assert r.status_code == 404
