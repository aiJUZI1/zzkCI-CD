from __future__ import annotations

import time

from .service import Service


def run_forever(service: Service, interval: float = 1.0) -> None:
    """Poll for due retries forever (used by the worker entrypoint)."""
    while True:
        service.process_due()
        time.sleep(interval)
