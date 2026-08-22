from __future__ import annotations

import json
import shutil
import subprocess
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _console() -> str:
    discovered = shutil.which("realpath")
    if discovered:
        return discovered
    scripts_dir = Path(sysconfig.get_path("scripts"))
    for name in ("realpath.exe", "realpath"):
        candidate = scripts_dir / name
        if candidate.is_file():
            return str(candidate)
    raise AssertionError(
        "installed realpath console script not found; "
        f"PATH lookup failed and no script was found in {scripts_dir}"
    )


def test_console_discovery_matches_shell_or_scripts_dir() -> None:
    helper = Path(_console())
    assert helper.is_file()
    discovered = shutil.which("realpath")
    if discovered is not None:
        assert helper.resolve() == Path(discovered).resolve()
        return
    scripts_dir = Path(sysconfig.get_path("scripts"))
    assert helper.parent.resolve() == scripts_dir.resolve()
    assert helper.name in {"realpath", "realpath.exe"}


def test_installed_console_script_runs_external_project(tmp_path: Path) -> None:
    app_dir = tmp_path / "sample_app"
    app_dir.mkdir()
    (app_dir / "__init__.py").write_text("", encoding="utf-8")
    (app_dir / "main.py").write_text(
        """
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

def gate():
    return True

async def ping(request):
    gate()
    return JSONResponse({"ok": True})

def create_app():
    return Starlette(routes=[Route("/ping", ping)])
""",
        encoding="utf-8",
    )
    config = tmp_path / "realpath.yaml"
    config.write_text(
        """
version: 1
application:
  factory: sample_app.main:create_app
checks:
  - name: ping-uses-gate
    request:
      path: /ping
    expect:
      status: 200
    runtime:
      required_calls:
        - sample_app.main:gate
""",
        encoding="utf-8",
    )
    result = subprocess.run(
        [_console(), "verify", "--config", str(config)],
        cwd=str(tmp_path),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    assert "REALPATH STATUS: PASS" in result.stdout


def test_console_script_typo_target_exits_2(tmp_path: Path) -> None:
    config = tmp_path / "realpath.yaml"
    config.write_text(
        """
version: 1
application:
  factory: realpath.doctor:create_doctor_app
checks:
  - name: bad
    request:
      path: /probe
    expect:
      status: 200
    runtime:
      required_calls:
        - realpath.doctor:DoesNotExist
""",
        encoding="utf-8",
    )
    result = subprocess.run(
        [_console(), "verify", "--config", str(config)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "TARGET RESOLUTION ERROR" in result.stderr
    assert "FAIL" not in result.stderr.split("REALPATH STATUS:")[-1]


def test_console_script_json_and_evidence(tmp_path: Path) -> None:
    evidence = tmp_path / "bundle.json"
    config = ROOT / "tests/fixtures/payment_app/realpath.secure.yaml"
    result = subprocess.run(
        [
            _console(),
            "verify",
            "--config",
            str(config),
            "--json",
            "--evidence-out",
            str(evidence),
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    payload = json.loads(result.stdout)
    assert payload["status"] == "pass"
    bundle = json.loads(evidence.read_text(encoding="utf-8"))
    assert bundle["status"] == "pass"
    assert bundle["config_sha256"]
    assert bundle["source_fingerprint"]["value"]
    shutil.rmtree(tmp_path / "unused", ignore_errors=True)
