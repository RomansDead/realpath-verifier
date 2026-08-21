from __future__ import annotations

import json
from pathlib import Path

from realpath.config import load_config
from realpath.evidence import build_evidence, sha256_file
from realpath.runner import run_path

ROOT = Path(__file__).resolve().parents[1]


def test_build_evidence_redacts_and_hashes(tmp_path: Path) -> None:
    config_path = tmp_path / "realpath.yaml"
    config_path.write_text(
        """
version: 1
application:
  factory: realpath.doctor:create_doctor_app
checks:
  - name: probe
    request:
      path: /probe
      headers:
        Authorization: Bearer super-secret
        X-User: demo
    expect:
      status: 200
    runtime:
      required_calls:
        - realpath.doctor:doctor_probe
""",
        encoding="utf-8",
    )
    result = run_path(config_path)
    evidence_path = tmp_path / "evidence.json"
    payload = build_evidence(
        result=result,
        config=load_config(config_path),
        config_path=config_path,
        cwd=ROOT,
        evidence_path=evidence_path,
        exit_classification="pass" if result.status == "pass" else "fail",
    )
    dumped = json.dumps(payload)
    assert "super-secret" not in dumped
    assert payload["config_sha256"] == sha256_file(config_path)
    assert payload["source_fingerprint"]["value"]
    assert payload["realpath_version"]
    assert payload["checks"][0]["request"]["headers_present"] == [
        "Authorization",
        "X-User",
    ]
    assert "Authorization" in payload["checks"][0]["request"]["sensitive_headers_present"]
    assert result.status == payload["status"]
