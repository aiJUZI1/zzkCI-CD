"""Create a source-only zip of the project (excludes venv and caches)."""

from __future__ import annotations

import os
import zipfile


def main() -> None:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = root + ".zip"
    exclude_dirs = {".venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".git", "htmlcov"}
    exclude_files = {".coverage", "ci_retry.db", "coverage.xml"}
    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in exclude_dirs]
            for name in filenames:
                if name in exclude_files or name.endswith(".pyc"):
                    continue
                full = os.path.join(dirpath, name)
                rel = os.path.relpath(full, root)
                zf.write(full, os.path.join("ci-retry-monitor", rel))
                count += 1
    size_mb = os.path.getsize(out) / 1024 / 1024
    print(f"files={count} zip={out} size_mb={size_mb:.3f}")


if __name__ == "__main__":
    main()
