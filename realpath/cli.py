from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

from realpath import __version__
from realpath.config import load_config
from realpath.errors import RealPathError, TargetError, TraceError
from realpath.evidence import build_evidence, write_evidence
from realpath.paths import prepare_import_path
from realpath.reporting import format_human, format_json, format_target_error
from realpath.runner import run_config


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="realpath",
        description=(
            "Verify application invariants by exercising real ASGI entrypoints "
            "and collecting independent runtime evidence about the Python code "
            "paths that handled them."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"realpath {__version__}",
    )
    sub = parser.add_subparsers(dest="command")
    verify = sub.add_parser(
        "verify",
        help="Run RealPath checks from a YAML configuration file.",
    )
    verify.add_argument(
        "--config",
        default="realpath.yaml",
        help="Path to configuration file (default: ./realpath.yaml)",
    )
    verify.add_argument(
        "--verbose",
        action="store_true",
        help="Include additional observed-call evidence.",
    )
    verify.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Write machine-readable JSON to stdout.",
    )
    verify.add_argument(
        "--evidence-out",
        default="",
        help="Write a redacted evidence bundle JSON file.",
    )
    sub.add_parser("doctor", help="Run RealPath environment self-tests.")
    return parser


def _exit_for(status: str) -> int:
    if status == "pass":
        return 0
    if status == "fail":
        return 1
    return 2


def _verify(args: argparse.Namespace) -> int:
    config_path = Path(args.config)
    prepare_import_path(config_path)
    verbose = bool(args.verbose)
    as_json = bool(args.as_json)
    try:
        config = load_config(config_path)
        result = run_config(config, cwd=Path.cwd())
    except TargetError as exc:
        text = format_target_error(str(exc))
        if as_json:
            sys.stdout.write(
                format_json(
                    __import__("realpath.models", fromlist=["RunResult"]).RunResult(
                        status="error",
                        application="",
                        checks=[],
                        error_message=str(exc),
                    )
                )
            )
        else:
            print(text, end="", file=sys.stderr)
        return 2
    except TraceError as exc:
        print(str(exc).rstrip() + "\n\nREALPATH STATUS: ERROR\n", file=sys.stderr)
        return 2
    except RealPathError as exc:
        print(str(exc), file=sys.stderr)
        if verbose and exc.__cause__ is not None:
            traceback.print_exception(exc.__cause__)
        return exc.exit_code
    except Exception as exc:
        print(f"Execution error:\n{type(exc).__name__}: {exc}", file=sys.stderr)
        if verbose:
            traceback.print_exc()
        return 2

    if as_json:
        sys.stdout.write(format_json(result, verbose=verbose))
    else:
        sys.stdout.write(format_human(result, verbose=verbose))

    exit_code = _exit_for(result.status)
    classification = {"0": "pass", "1": "fail", "2": "error"}[str(exit_code)]
    if args.evidence_out:
        evidence_path = Path(args.evidence_out)
        payload = build_evidence(
            result=result,
            config=config,
            config_path=config_path,
            cwd=Path.cwd(),
            evidence_path=evidence_path,
            exit_classification=classification,
        )
        write_evidence(evidence_path, payload)
    return exit_code


def _doctor() -> int:
    from realpath.doctor import format_doctor, run_doctor

    checks, environment, code = run_doctor()
    sys.stdout.write(format_doctor(checks, environment))
    return code


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help(sys.stderr)
        return 2
    if args.command == "doctor":
        return _doctor()
    return _verify(args)
