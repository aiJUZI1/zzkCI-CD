from __future__ import annotations

import os
import time
from collections.abc import Callable

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .models import FailureEvent
from .policy import RetryPolicy
from .provider import CIProvider, MockProvider
from .service import Service
from .store import Store


class WebhookPayload(BaseModel):
    event_id: str = Field(min_length=1)
    pipeline_id: str = Field(min_length=1)
    build_id: str = Field(min_length=1)
    status: str = "FAILED"
    log: str = ""


def create_app(
    db_path: str | None = None,
    provider: CIProvider | None = None,
    policy: RetryPolicy | None = None,
    clock: Callable[[], float] | None = None,
) -> FastAPI:
    """Build the FastAPI app (factory; no module-level side effects)."""
    db_path = db_path or os.getenv("CI_RETRY_DB", "ci_retry.db")
    store = Store(db_path)
    provider = provider or MockProvider()
    policy = policy or RetryPolicy(
        max_retries=int(os.getenv("CI_MAX_RETRIES", "3")),
        base_delay=float(os.getenv("CI_BASE_DELAY", "30")),
        factor=float(os.getenv("CI_FACTOR", "2")),
        max_delay=float(os.getenv("CI_MAX_DELAY", "3600")),
        jitter=float(os.getenv("CI_JITTER", "0.2")),
    )
    service = Service(
        store=store, provider=provider, policy=policy, clock=clock or time.time
    )

    app = FastAPI(title="CI Retry Monitor", version="0.1.0")
    app.state.service = service
    app.state.store = store

    @app.post("/webhook/ci-failed", status_code=202)
    def ci_failed(payload: WebhookPayload) -> dict:
        event = FailureEvent(
            event_id=payload.event_id,
            pipeline_id=payload.pipeline_id,
            build_id=payload.build_id,
            log=payload.log,
        )
        return service.handle_failure(event).to_dict()

    @app.get("/health")
    def health() -> dict:
        return {"ok": True}

    @app.get("/api/runs")
    def list_runs(limit: int = 100) -> list[dict]:
        return [r.to_dict() for r in store.list_runs(limit=limit)]

    @app.get("/api/runs/{event_id}")
    def get_run(event_id: str) -> dict:
        run = store.get(event_id)
        if run is None:
            raise HTTPException(status_code=404, detail="run not found")
        return run.to_dict()

    @app.post("/internal/tick")
    def tick() -> list[dict]:
        return [r.to_dict() for r in service.process_due()]

    return app
