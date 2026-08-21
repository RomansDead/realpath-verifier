from __future__ import annotations

from pathlib import Path

import pytest

from realpath.errors import LoadError, ServerError
from realpath.runner import run_path

ROOT = Path(__file__).resolve().parents[1]


def test_app_import_failure(tmp_path: Path) -> None:
    path = tmp_path / "realpath.yaml"
    path.write_text(
        """
version: 1
application:
  factory: no.such.module:create_app
checks:
  - name: x
    request:
      path: /x
    expect:
      status: 200
""",
        encoding="utf-8",
    )
    with pytest.raises(LoadError, match="Could not import"):
        run_path(path)


def test_factory_exception(tmp_path: Path) -> None:
    path = tmp_path / "realpath.yaml"
    path.write_text(
        """
version: 1
application:
  factory: tests.fixtures.broken_factory:create_app
checks:
  - name: x
    request:
      path: /x
    expect:
      status: 200
""",
        encoding="utf-8",
    )
    with pytest.raises(LoadError, match="factory boom|RuntimeError"):
        run_path(path)


def test_server_startup_failure(tmp_path: Path) -> None:
    path = tmp_path / "realpath.yaml"
    path.write_text(
        """
version: 1
application:
  factory: tests.fixtures.broken_factory:create_app
execution:
  mode: server
checks:
  - name: x
    request:
      path: /x
    expect:
      status: 200
""",
        encoding="utf-8",
    )
    with pytest.raises((LoadError, ServerError)):
        run_path(path)
