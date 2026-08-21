from __future__ import annotations

import json
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx

from realpath.config import ApplicationConfig, RequestConfig
from realpath.errors import ServerError
from realpath.targets import ResolvedTarget
from realpath.tracer import WatchEvent


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_file(path: Path, timeout: float) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if path.is_file():
            return True
        time.sleep(0.05)
    return False


class ServerSession:
    def __init__(
        self,
        application: ApplicationConfig,
        watch: list[ResolvedTarget],
        cwd: Path,
    ) -> None:
        self.application = application
        self.watch = watch
        self.cwd = cwd
        self.port = 0
        self.pid: int | None = None
        self._proc: subprocess.Popen[str] | None = None
        self._ipc: Path | None = None
        self._tmpdir = None

    def start(self) -> None:
        import tempfile

        self._tmpdir = tempfile.TemporaryDirectory(prefix="realpath-server-")
        ipc = Path(self._tmpdir.name)
        self._ipc = ipc
        (ipc / "watch.json").write_text(
            json.dumps([item.ref for item in self.watch]),
            encoding="utf-8",
        )
        self.port = _free_port()
        cmd = [
            sys.executable,
            "-m",
            "realpath.server_worker",
            "--ipc-dir",
            str(ipc),
            "--port",
            str(self.port),
            "--cwd",
            str(self.cwd),
        ]
        if self.application.factory:
            cmd.extend(["--factory", self.application.factory])
        else:
            cmd.extend(["--app", self.application.app or ""])
        env = dict(**__import__("os").environ)
        pythonpath = str(self.cwd.resolve())
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            pythonpath if not existing else pythonpath + __import__("os").pathsep + existing
        )
        self._proc = subprocess.Popen(
            cmd,
            cwd=str(self.cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.pid = self._proc.pid
        error_file = ipc / "error.json"
        ready_file = ipc / "ready.json"
        deadline = time.time() + 20
        while time.time() < deadline:
            if error_file.is_file():
                payload = json.loads(error_file.read_text(encoding="utf-8"))
                self.stop()
                raise ServerError(
                    "Local server failed to start:\n"
                    f"{payload.get('error', 'unknown error')}"
                )
            if ready_file.is_file() and self._proc.poll() is None:
                break
            if self._proc.poll() is not None:
                stderr = self._proc.stderr.read() if self._proc.stderr else ""
                if error_file.is_file():
                    payload = json.loads(error_file.read_text(encoding="utf-8"))
                    raise ServerError(
                        "Local server failed to start:\n"
                        f"{payload.get('error', stderr)}"
                    )
                raise ServerError(
                    "Local server process exited before becoming ready.\n"
                    f"{stderr}"
                )
            time.sleep(0.05)
        else:
            self.stop()
            raise ServerError("Local server did not become ready in time.")
        self._wait_health()

    def _wait_health(self) -> None:
        url = f"http://127.0.0.1:{self.port}/__realpath__/health"
        deadline = time.time() + 10
        last_error = ""
        while time.time() < deadline:
            try:
                response = httpx.get(url, timeout=1.0)
                if response.status_code == 200:
                    return
                last_error = f"status {response.status_code}"
            except Exception as exc:
                last_error = str(exc)
            time.sleep(0.05)
        self.stop()
        raise ServerError(f"Local server health check failed: {last_error}")

    def request(self, request: RequestConfig) -> tuple[httpx.Response, dict[str, Any]]:
        assert self._ipc is not None
        trace_path = self._ipc / "last_trace.json"
        if trace_path.exists():
            trace_path.unlink()
        url = f"http://127.0.0.1:{self.port}{request.path}"
        response = httpx.request(
            request.method,
            url,
            headers=request.headers,
            params=request.query or None,
            json=request.json_body,
            timeout=15.0,
        )
        if not _wait_file(trace_path, 5.0):
            raise ServerError("Local server did not publish runtime trace evidence.")
        trace = json.loads(trace_path.read_text(encoding="utf-8"))
        return response, trace

    def stop(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
        if self._tmpdir is not None:
            self._tmpdir.cleanup()
            self._tmpdir = None


def events_from_trace(trace: dict[str, Any]) -> list[WatchEvent]:
    events = []
    for item in trace.get("events", []):
        events.append(
            WatchEvent(
                index=int(item["index"]),
                ref=str(item["ref"]),
                identity=str(item.get("identity", "")),
            )
        )
    return events
