"""Make the user's project importable when RealPath is invoked as an installed CLI."""

from __future__ import annotations

import sys
from pathlib import Path


def find_project_root(start: Path) -> Path | None:
    here = start.resolve()
    for candidate in [here, *here.parents]:
        if (candidate / "pyproject.toml").is_file() or (candidate / "setup.py").is_file():
            return candidate
    return None


def prepare_import_path(config_path: Path | None = None) -> None:
    """Insert cwd, config dir, and project root onto sys.path (console-script safe)."""
    roots: list[Path] = [Path.cwd().resolve()]
    if config_path is not None:
        config_path = config_path.resolve()
        roots.append(config_path.parent)
        found = find_project_root(config_path.parent)
        if found is not None:
            roots.append(found)
    cwd_root = find_project_root(Path.cwd())
    if cwd_root is not None:
        roots.append(cwd_root)
    seen: set[str] = set()
    for root in roots:
        text = str(root)
        if text in seen:
            continue
        seen.add(text)
        if text not in sys.path:
            sys.path.insert(0, text)
