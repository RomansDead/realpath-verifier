from __future__ import annotations

import time
from pathlib import Path

from realpath.runner import run_path

ROOT = Path(__file__).resolve().parents[1]


def test_tracing_overhead_stays_bounded() -> None:
    started = time.perf_counter()
    result = run_path(ROOT / "tests/fixtures/payment_app/realpath.secure.yaml")
    elapsed = time.perf_counter() - started
    assert result.status == "pass"
    events = result.checks[0].event_count
    assert events > 0
    assert events < 500_000
    assert elapsed < 30
