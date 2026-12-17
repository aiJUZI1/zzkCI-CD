from __future__ import annotations

import re

from .models import Verdict

# Ordered rules: first match wins. Unknown logs stay NON_RETRYABLE so the
# tool never retries a failure it does not understand.
RULES: list[tuple[str, Verdict, str]] = [
    (r"401|403|unauthorized|token.*(expired|invalid)|凭证|密码错误|许可证|license",
     Verdict.NON_RETRYABLE, "credential"),
    (r"timeout|timed out|connection reset|502|503|504|runner.*(lost|offline)|构建机.*(离线|异常)",
     Verdict.RETRYABLE, "infra"),
    (r"disk full|no space left|磁盘.*满", Verdict.NON_RETRYABLE, "storage"),
    (r"\bassertion\b|\btest\b.*\bfailed\b|测试.*失败", Verdict.NON_RETRYABLE, "test"),
]


def classify(log: str) -> tuple[Verdict, str]:
    """Return (verdict, category) for a CI failure log."""
    for pattern, verdict, category in RULES:
        if re.search(pattern, log, flags=re.IGNORECASE):
            return verdict, category
    return Verdict.NON_RETRYABLE, "unknown"
