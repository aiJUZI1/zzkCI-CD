from __future__ import annotations

import json
import urllib.request


def main() -> None:
    payload = {
        "event_id": "demo-001",
        "pipeline_id": "pipeline-demo",
        "build_id": "build-42",
        "status": "FAILED",
        "log": "runner lost connection: timeout after 600s",
    }
    req = urllib.request.Request(
        "http://127.0.0.1:8000/webhook/ci-failed",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as resp:
        print(resp.status, resp.read().decode("utf-8"))


if __name__ == "__main__":
    main()
