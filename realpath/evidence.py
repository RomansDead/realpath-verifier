from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from realpath import __version__
from realpath.config import RealPathConfig
from realpath.models import RunResult
from realpath.privacy import is_sensitive_header

EVIDENCE_SCHEMA = 1

_SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "build",
    "dist",
    "htmlcov",
    "node_modules",
    ".tox",
}
_SKIP_SUFFIXES = {".pyc", ".pyo", ".whl", ".egg"}
_INCLUDE_SUFFIXES = {".py", ".yaml", ".yml", ".toml", ".md", ".cff"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def source_fingerprint(root: Path, *, extra_exclude: Path | None = None) -> dict[str, Any]:
    """Hash project source files under root.

    Includes .py/.yaml/.yml/.toml/.md/.cff. Excludes virtualenvs, git, caches,
    build/dist output, coverage output, and an evidence file being written.
    """
    root = root.resolve()
    extra = extra_exclude.resolve() if extra_exclude else None
    digest = hashlib.sha256()
    files: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            name
            for name in dirnames
            if name not in _SKIP_DIRS and not name.endswith(".egg-info")
        ]
        for name in sorted(filenames):
            path = Path(dirpath) / name
            if extra is not None and path.resolve() == extra:
                continue
            suffix = path.suffix.lower()
            if suffix in _SKIP_SUFFIXES or suffix not in _INCLUDE_SUFFIXES:
                continue
            rel = path.resolve().relative_to(root).as_posix()
            payload = path.read_bytes()
            digest.update(rel.encode("utf-8"))
            digest.update(b"\0")
            digest.update(payload)
            digest.update(b"\0")
            files.append(rel)
    return {
        "algorithm": "sha256",
        "value": digest.hexdigest(),
        "root": str(root),
        "file_count": len(files),
        "files": files,
    }


def git_info(root: Path) -> dict[str, Any]:
    def _run(args: list[str]) -> str | None:
        try:
            result = subprocess.run(
                args,
                cwd=root,
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        if result.returncode != 0:
            return None
        return result.stdout.strip()

    commit = _run(["git", "rev-parse", "HEAD"])
    if commit is None:
        return {"available": False}
    porcelain = _run(["git", "status", "--porcelain"]) or ""
    return {
        "available": True,
        "commit": commit,
        "dirty": bool(porcelain),
    }


def build_evidence(
    *,
    result: RunResult,
    config: RealPathConfig,
    config_path: Path,
    cwd: Path,
    evidence_path: Path,
    exit_classification: str,
) -> dict[str, Any]:
    config_bytes = config_path.read_bytes()
    checks_out: list[dict[str, Any]] = []
    for check_cfg, check in zip(config.checks, result.checks, strict=False):
        sensitive = [
            name for name in check_cfg.request.headers if is_sensitive_header(name)
        ]
        checks_out.append(
            {
                "name": check.name,
                "status": check.status,
                "reason": check.reason,
                "request": {
                    "method": check.request_method,
                    "path": check.request_path,
                    "headers_present": list(check_cfg.request.headers.keys()),
                    "sensitive_headers_present": sensitive,
                    "json_keys": (
                        list(check_cfg.request.json_body.keys())
                        if isinstance(check_cfg.request.json_body, dict)
                        else None
                    ),
                },
                "behavior": {
                    "expected_status": check.behavior.expected_status,
                    "observed_status": check.behavior.observed_status,
                    "status": check.behavior.status,
                    "failures": check.behavior.failures,
                },
                "runtime": {
                    "required_calls": [item.__dict__ for item in check.required_calls],
                    "forbidden_calls": [item.__dict__ for item in check.forbidden_calls],
                    "ordered_calls": {
                        "status": check.ordered_calls.status,
                        "reason": check.ordered_calls.reason,
                        "steps": [step.__dict__ for step in check.ordered_calls.steps],
                    },
                    "event_count": check.event_count,
                    "calibrated": check.calibrated,
                },
            }
        )
    return {
        "schema_version": EVIDENCE_SCHEMA,
        "realpath_version": __version__,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "config_path": str(config_path),
        "config_sha256": sha256_file(config_path) if config_path.is_file() else sha256_bytes(config_bytes),
        "execution_mode": result.execution_mode,
        "isolation": result.isolation,
        "application": result.application,
        "python_version": result.python_version or sys.version.split()[0],
        "platform": result.platform or platform.platform(),
        "source_fingerprint": source_fingerprint(cwd, extra_exclude=evidence_path),
        "git": git_info(cwd),
        "checks": checks_out,
        "status": result.status,
        "exit_classification": exit_classification,
        "error_message": result.error_message,
    }


def write_evidence(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
