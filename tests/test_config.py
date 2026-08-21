from __future__ import annotations

from pathlib import Path

import pytest

from realpath.config import load_config
from realpath.errors import ConfigError

ROOT = Path(__file__).resolve().parents[1]


def test_valid_factory_config_accepted(tmp_path: Path) -> None:
    path = tmp_path / "realpath.yaml"
    path.write_text(
        """
version: 1
application:
  factory: some.app:create_app
checks:
  - name: ok
    request:
      method: GET
      path: /health
    expect:
      status: 200
""",
        encoding="utf-8",
    )
    config = load_config(path)
    assert config.application.factory == "some.app:create_app"
    assert config.application.app is None
    assert len(config.checks) == 1
    assert config.checks[0].request.method == "GET"


def test_valid_app_object_config_accepted(tmp_path: Path) -> None:
    path = tmp_path / "realpath.yaml"
    path.write_text(
        """
application:
  app: some.app:app
checks:
  - name: ok
    request:
      path: /health
    expect:
      status: 200
""",
        encoding="utf-8",
    )
    config = load_config(path)
    assert config.application.app == "some.app:app"


def test_factory_and_app_together_rejected(tmp_path: Path) -> None:
    path = tmp_path / "realpath.yaml"
    path.write_text(
        """
application:
  factory: some.app:create_app
  app: some.app:app
checks:
  - name: ok
    request:
      path: /x
    expect:
      status: 200
""",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="exactly one"):
        load_config(path)


def test_missing_path_rejected(tmp_path: Path) -> None:
    path = tmp_path / "realpath.yaml"
    path.write_text(
        """
application:
  factory: some.app:create_app
checks:
  - name: ok
    request:
      method: GET
    expect:
      status: 200
""",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="path"):
        load_config(path)


def test_unknown_field_rejected(tmp_path: Path) -> None:
    path = tmp_path / "realpath.yaml"
    path.write_text(
        """
application:
  factory: some.app:create_app
  extra_typo: true
checks:
  - name: ok
    request:
      path: /x
    expect:
      status: 200
""",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError):
        load_config(path)


def test_multiple_checks_parsed(tmp_path: Path) -> None:
    path = tmp_path / "realpath.yaml"
    path.write_text(
        """
application:
  factory: some.app:create_app
checks:
  - name: one
    request:
      path: /a
    expect:
      status: 200
    runtime:
      required_calls:
        - some.mod:Fn.one
  - name: two
    request:
      method: POST
      path: /b
      json:
        amount: 1
    expect:
      status: 403
    runtime:
      forbidden_calls:
        - some.mod:Fn.two
""",
        encoding="utf-8",
    )
    config = load_config(path)
    assert [c.name for c in config.checks] == ["one", "two"]
    assert config.checks[0].runtime.required_calls == ["some.mod:Fn.one"]
    assert config.checks[1].request.method == "POST"
    assert config.checks[1].request.json_body == {"amount": 1}


def test_missing_file_rejected(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="File not found"):
        load_config(tmp_path / "missing.yaml")


def test_example_yaml_files_load() -> None:
    vulnerable = load_config(ROOT / "examples/dead_owner_scope/realpath.vulnerable.yaml")
    fixed = load_config(ROOT / "examples/dead_owner_scope/realpath.fixed.yaml")
    assert len(vulnerable.checks) == 1
    assert len(fixed.checks) == 2
    assert vulnerable.application.factory is not None
    assert "create_vulnerable_app" in vulnerable.application.factory
    assert "create_fixed_app" in (fixed.application.factory or "")
