from __future__ import annotations

import json

from realpath.models import CallResult, CheckResult, RunResult


def _short_name(target: str) -> str:
    _, _, name = target.partition(":")
    return name or target


def _mark(status: str) -> str:
    return {"pass": "PASS", "fail": "FAIL", "error": "ERROR"}.get(status, status.upper())


def _call_block(title: str, items: list[CallResult]) -> list[str]:
    if not items:
        return []
    lines = ["RUNTIME PATH", title]
    for item in items:
        lines.append(_short_name(item.target))
        lines.append(f"Expected calls: {item.expected}")
        lines.append(f"Observed calls: {item.observed_count}")
        lines.append(f"Result: {_mark(item.status)}")
        lines.append("")
    return lines


def _ordered_block(check: CheckResult) -> list[str]:
    ordered = check.ordered_calls
    if not ordered.steps:
        return []
    lines = ["ORDERED RUNTIME PATH", ""]
    for index, step in enumerate(ordered.steps, start=1):
        lines.append(f"{index}. {_short_name(step.target)}")
        if step.first_event_index is None:
            lines.append("   first observed event: (not observed)")
        else:
            lines.append(f"   first observed event: {step.first_event_index}")
        lines.append("")
    lines.append(_mark(ordered.status))
    if ordered.reason:
        lines.append(ordered.reason)
    lines.append("")
    return lines


def format_human(result: RunResult, *, verbose: bool = False) -> str:
    lines: list[str] = [
        "REALPATH",
        "========",
        "",
        "Application",
        "-----------",
        result.application,
        "",
        "Execution",
        "---------",
        f"mode: {result.execution_mode}",
        f"isolation: {result.isolation}",
        "",
    ]
    if result.error_message and not result.checks:
        lines.append(result.error_message)
        lines.append("")
        lines.append(f"REALPATH STATUS: {_mark(result.status)}")
        return "\n".join(lines).rstrip() + "\n"
    for check in result.checks:
        lines.extend(_format_check(check, verbose=verbose))
        lines.append("")
    lines.append("VERDICT")
    lines.append("-------")
    for check in result.checks:
        lines.append(f"{check.name}: {_mark(check.status)}")
    lines.append("")
    lines.append(f"REALPATH STATUS: {_mark(result.status)}")
    return "\n".join(lines).rstrip() + "\n"


def _format_check(check: CheckResult, *, verbose: bool) -> list[str]:
    rule = "-" * max(8, len(f"Check: {check.name}"))
    lines = [
        f"Check: {check.name}",
        rule,
        "",
        "REQUEST",
        f"{check.request_method} {check.request_path}",
        "",
        "BEHAVIOR",
        f"Expected status: {check.behavior.expected_status}",
        f"Observed status: {check.behavior.observed_status}",
        f"Result: {_mark(check.behavior.status)}",
        "",
    ]
    if check.behavior.failures and check.behavior.status == "fail":
        for failure in check.behavior.failures:
            if failure.startswith("status:"):
                continue
            lines.append(failure)
        if any(not f.startswith("status:") for f in check.behavior.failures):
            lines.append("")
    lines.extend(_call_block("Required calls", check.required_calls))
    lines.extend(_call_block("Forbidden calls", check.forbidden_calls))
    lines.extend(_ordered_block(check))
    lines.append("Reason:")
    lines.append(check.reason)
    if verbose:
        lines.append("")
        lines.append("Observed calls (verbose)")
        if not check.observed_counts:
            lines.append("(none)")
        else:
            for identity, count in sorted(check.observed_counts.items()):
                lines.append(f"{count:4d}  {identity}")
    return lines


def format_json(result: RunResult, *, verbose: bool = False) -> str:
    payload: dict[str, object] = {
        "status": result.status,
        "application": result.application,
        "execution_mode": result.execution_mode,
        "isolation": result.isolation,
        "error_message": result.error_message,
        "checks": [_check_json(check, verbose=verbose) for check in result.checks],
    }
    return json.dumps(payload, indent=2) + "\n"


def _check_json(check: CheckResult, *, verbose: bool) -> dict[str, object]:
    data: dict[str, object] = {
        "name": check.name,
        "status": check.status,
        "reason": check.reason,
        "request": {
            "method": check.request_method,
            "path": check.request_path,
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
    if verbose:
        data["observed_calls"] = check.observed_counts
    return data


def format_target_error(message: str) -> str:
    text = message.strip()
    if "REALPATH STATUS:" not in text:
        text = text.rstrip() + "\n\nREALPATH STATUS: ERROR"
    return text + "\n"
