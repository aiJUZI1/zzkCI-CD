import pytest

from app.classifier import classify
from app.models import Verdict


@pytest.mark.parametrize(
    ("log", "verdict", "category"),
    [
        ("run failed: 401 Unauthorized", Verdict.NON_RETRYABLE, "credential"),
        ("license expired", Verdict.NON_RETRYABLE, "credential"),
        ("凭证已过期", Verdict.NON_RETRYABLE, "credential"),
        ("worker timeout after 600s", Verdict.RETRYABLE, "infra"),
        ("runner lost connection", Verdict.RETRYABLE, "infra"),
        ("502 bad gateway", Verdict.RETRYABLE, "infra"),
        ("构建机离线", Verdict.RETRYABLE, "infra"),
        ("disk full", Verdict.NON_RETRYABLE, "storage"),
        ("test assertion failed", Verdict.NON_RETRYABLE, "test"),
        ("latest build failed", Verdict.NON_RETRYABLE, "unknown"),
        ("something weird happened", Verdict.NON_RETRYABLE, "unknown"),
    ],
)
def test_classify(log, verdict, category):
    assert classify(log) == (verdict, category)
