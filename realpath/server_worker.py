"""Child process for execution.mode = server. Safe with Windows spawn."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from realpath.errors import TraceError
from realpath.paths import prepare_import_path
from realpath.targets import ResolvedTarget, resolve_runtime_refs
from realpath.tracer import CallTracer


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload), encoding="utf-8")
    tmp.replace(path)


async def _send_json(send: Any, status: int, payload: dict[str, Any]) -> None:
    raw = json.dumps(payload).encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [[b"content-type", b"application/json; charset=utf-8"]],
        }
    )
    await send({"type": "http.response.body", "body": raw})


class TracingASGI:
    def __init__(self, app: Any, ipc_dir: Path, watch: list[ResolvedTarget]) -> None:
        self.app = app
        self.ipc_dir = ipc_dir
        self.watch = watch

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        if path == "/__realpath__/health":
            await _send_json(send, 200, {"ok": True})
            return
        with CallTracer(watch=self.watch) as tracer:
            await self.app(scope, receive, send)
            _write_json(
                self.ipc_dir / "last_trace.json",
                {
                    "calibrated": tracer.calibrated,
                    "event_count": tracer.event_count,
                    "counts": {item.ref: tracer.count_resolved(item) for item in self.watch},
                    "events": [
                        {
                            "index": item.index,
                            "ref": item.ref,
                            "identity": item.identity,
                        }
                        for item in tracer.watch_events
                    ],
                },
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="realpath-server-worker")
    parser.add_argument("--ipc-dir", required=True)
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--cwd", required=True)
    parser.add_argument("--factory", default="")
    parser.add_argument("--app", default="")
    args = parser.parse_args(argv)
    cwd = Path(args.cwd)
    ipc_dir = Path(args.ipc_dir)
    try:
        prepare_import_path()
        if str(cwd.resolve()) not in sys.path:
            sys.path.insert(0, str(cwd.resolve()))
        from realpath.config import ApplicationConfig
        from realpath.loader import load_application

        if bool(args.factory) == bool(args.app):
            raise RuntimeError("Specify exactly one of --factory or --app")
        application = ApplicationConfig(
            factory=args.factory or None,
            app=args.app or None,
        )
        watch_refs = json.loads((ipc_dir / "watch.json").read_text(encoding="utf-8"))
        watch = list(resolve_runtime_refs(watch_refs).values())
        with CallTracer(watch=watch) as probe:
            if not probe.calibrated:
                raise TraceError("child tracer calibration failed")
        app = load_application(application)
        wrapped = TracingASGI(app, ipc_dir, watch)
        _write_json(
            ipc_dir / "ready.json",
            {"ok": True, "port": args.port, "pid": os.getpid()},
        )
        import uvicorn

        config = uvicorn.Config(
            wrapped,
            host="127.0.0.1",
            port=args.port,
            log_level="warning",
            lifespan="off",
        )
        uvicorn.Server(config).run()
        return 0
    except Exception as exc:
        _write_json(
            ipc_dir / "error.json",
            {"ok": False, "error": f"{type(exc).__name__}: {exc}"},
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
