"""Run the backend's non-fixing checks with the selected Python interpreter."""

import subprocess
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    checks = (
        ("Lint", "ruff", "check", "."),
        ("Formatting", "ruff", "format", "--check", "."),
        ("Types", "mypy", "src", "scripts", "migrations"),
        ("Tests", "pytest"),
    )
    for label, module, *arguments in checks:
        print(f"\n[backend] {label}", flush=True)
        result = subprocess.run(
            [sys.executable, "-m", module, *arguments],
            cwd=BACKEND_ROOT,
            check=False,
        )
        if result.returncode:
            print(f"[backend] {label} failed; stopping.", flush=True)
            return result.returncode
    print("\n[backend] All checks passed.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
