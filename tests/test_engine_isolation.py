from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "realpath"

_BANNED = (
    "alice",
    "bob",
    "ownerscope",
    "mem-alice",
    "mem-bob",
    "dead_owner_scope",
    "fraudcheck",
    "default_reviewer",
    "assign_default_human",
    "verify_human_actor",
    "false_human_provenance",
)


def test_engine_has_no_demo_or_fixture_assumptions() -> None:
    """Production RealPath code must not hardcode the included examples."""
    hits: list[str] = []
    for path in ENGINE.rglob("*.py"):
        text = path.read_text(encoding="utf-8").lower()
        for token in _BANNED:
            if token in text:
                hits.append(f"{path.relative_to(ROOT)}: {token}")
    assert hits == []
