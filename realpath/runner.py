from __future__ import annotations

import platform
import sys
import warnings
from pathlib import Path

warnings.filterwarnings(
    "ignore",
    message="Using `httpx` with `starlette.testclient`",
)

from starlette.testclient import TestClient

from realpath.assertions import (
    evaluate_behavior,
    evaluate_ordered_calls,
    evaluate_runtime,
)
from realpath.config import CheckConfig, RealPathConfig, RequestConfig, load_config
from realpath.loader import load_application
from realpath.models import CheckResult, OrderedResult, RunResult
from realpath.paths import prepare_import_path
from realpath.targets import ResolvedTarget, resolve_runtime_refs
from realpath.tracer import CallTracer, TraceSnapshot


def _send(client: TestClient, request: RequestConfig) -> object:
    kwargs: dict[str, object] = {
        "method": request.method,
        "url": request.path,
        "headers": request.headers,
        "params": request.query or None,
    }
    if request.json_body is not None:
        kwargs["json"] = request.json_body
    return client.request(**kwargs)


def _all_runtime_refs(check: CheckConfig) -> list[str]:
    return [
        *check.runtime.required_calls,
        *check.runtime.forbidden_calls,
        *check.runtime.ordered_calls,
    ]


def _reason(check: CheckResult) -> str:
    if check.status == "error":
        return check.reason
    missing = [item.target for item in check.required_calls if item.status == "fail"]
    hit_forbidden = [item.target for item in check.forbidden_calls if item.status == "fail"]
    behavior_ok = check.behavior.status == "pass"
    order_ok = check.ordered_calls.status == "pass"
    if not behavior_ok and missing:
        return (
            "The HTTP response did not match the configured expectation, "
            "and a required implementation was not observed in the runtime path."
        )
    if missing:
        return "The required component was not observed in the runtime path."
    if hit_forbidden:
        return "A forbidden implementation path was observed during the request."
    if not order_ok:
        return check.ordered_calls.reason or "Expected ordering was not observed."
    if not behavior_ok:
        return "The HTTP response did not match the configured expectation."
    return "Behavior and runtime path matched the configured invariant."


def _finish_check(
    check: CheckConfig,
    response: object,
    tracer: CallTracer | TraceSnapshot,
    resolved: dict[str, ResolvedTarget],
) -> CheckResult:
    behavior = evaluate_behavior(response, check.expect)
    required, forbidden = evaluate_runtime(tracer, check.runtime, resolved)
    ordered = evaluate_ordered_calls(tracer.watch_events, check.runtime.ordered_calls)
    runtime_ok = all(item.status == "pass" for item in required + forbidden)
    status = (
        "pass"
        if behavior.status == "pass" and runtime_ok and ordered.status == "pass"
        else "fail"
    )
    result = CheckResult(
        name=check.name,
        status=status,
        behavior=behavior,
        required_calls=required,
        forbidden_calls=forbidden,
        ordered_calls=ordered,
        reason="",
        request_method=check.request.method,
        request_path=check.request.path,
        observed_counts=dict(tracer.counts),
        event_count=tracer.event_count,
        calibrated=tracer.calibrated,
    )
    result.reason = _reason(result)
    return result


def run_check(
    app: object,
    check: CheckConfig,
    resolved: dict[str, ResolvedTarget],
) -> CheckResult:
    watch = [resolved[ref] for ref in _all_runtime_refs(check)]
    with CallTracer(watch=watch) as tracer:
        with TestClient(app) as client:
            response = _send(client, check.request)
        return _finish_check(check, response, tracer, resolved)


def _overall_status(checks: list[CheckResult]) -> str:
    if any(item.status == "error" for item in checks):
        return "error"
    if checks and all(item.status == "pass" for item in checks):
        return "pass"
    return "fail"


def _new_result(config: RealPathConfig, checks: list[CheckResult]) -> RunResult:
    return RunResult(
        status=_overall_status(checks),
        application=config.application.ref,
        checks=checks,
        execution_mode=config.execution.mode,
        isolation=config.execution.isolation,
        python_version=sys.version.split()[0],
        platform=platform.platform(),
    )


def run_config_inprocess(config: RealPathConfig) -> RunResult:
    resolved_all: dict[str, ResolvedTarget] = {}
    for check in config.checks:
        resolved_all.update(resolve_runtime_refs(_all_runtime_refs(check)))
    checks: list[CheckResult] = []
    shared_app = None
    if config.execution.isolation == "shared" or config.application.app:
        shared_app = load_application(config.application)
    for check in config.checks:
        resolved = {ref: resolved_all[ref] for ref in _all_runtime_refs(check)}
        if shared_app is not None and (
            config.execution.isolation == "shared" or config.application.app
        ):
            app = shared_app
        else:
            app = load_application(config.application)
        checks.append(run_check(app, check, resolved))
    return _new_result(config, checks)


def run_config_server(config: RealPathConfig, cwd: Path) -> RunResult:
    from realpath.server import ServerSession

    resolved_all: dict[str, ResolvedTarget] = {}
    for check in config.checks:
        resolved_all.update(resolve_runtime_refs(_all_runtime_refs(check)))
    checks: list[CheckResult] = []
    if config.execution.isolation == "shared":
        session = ServerSession(
            config.application,
            list(resolved_all.values()),
            cwd,
        )
        session.start()
        try:
            for check in config.checks:
                resolved = {ref: resolved_all[ref] for ref in _all_runtime_refs(check)}
                response, trace = session.request(check.request)
                snapshot = TraceSnapshot(trace)
                checks.append(_finish_check(check, response, snapshot, resolved))
        finally:
            session.stop()
        return _new_result(config, checks)

    for check in config.checks:
        resolved = {ref: resolved_all[ref] for ref in _all_runtime_refs(check)}
        session = ServerSession(config.application, list(resolved.values()), cwd)
        session.start()
        try:
            response, trace = session.request(check.request)
            snapshot = TraceSnapshot(trace)
            checks.append(_finish_check(check, response, snapshot, resolved))
        finally:
            session.stop()
    return _new_result(config, checks)


def run_config(config: RealPathConfig, *, cwd: Path | None = None) -> RunResult:
    if config.execution.mode == "server":
        return run_config_server(config, cwd or Path.cwd())
    return run_config_inprocess(config)


def run_path(config_path: str | Path) -> RunResult:
    path = Path(config_path)
    prepare_import_path(path)
    config = load_config(path)
    return run_config(config, cwd=Path.cwd())
