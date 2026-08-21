from __future__ import annotations

import sys
import threading
from dataclasses import dataclass
from types import CodeType, FrameType
from typing import Any, Callable

from realpath.errors import TraceError
from realpath.sentinel import realpath_trace_sentinel
from realpath.targets import ResolvedTarget

_TRACER_FILENAME = __file__


@dataclass
class WatchEvent:
    index: int
    ref: str
    identity: str


def call_identity(frame: FrameType) -> str:
    module = frame.f_globals.get("__name__") or ""
    return f"{module}:{_qualname(frame)}"


def _qualname(frame: FrameType) -> str:
    code = frame.f_code
    qual = getattr(code, "co_qualname", None)
    if qual:
        return str(qual)
    name = code.co_name
    locals_ = frame.f_locals
    self_obj = locals_.get("self")
    if self_obj is not None:
        return f"{type(self_obj).__name__}.{name}"
    cls_obj = locals_.get("cls")
    if isinstance(cls_obj, type):
        return f"{cls_obj.__name__}.{name}"
    return name


def matches_call(identity: str, pattern: str) -> bool:
    import fnmatch

    identity = identity.strip()
    pattern = pattern.strip()
    if "*" in pattern:
        return fnmatch.fnmatchcase(identity, pattern)
    return identity == pattern


class CallTracer:
    """Observe Python function calls on this thread and newly created threads.

    Matching of configured targets uses code-object identity when a
    ResolvedTarget is supplied. String identities remain for verbose output
    and legacy tests.
    """

    calibration_hook: Callable[[], None] | None = None

    def __init__(self, watch: list[ResolvedTarget] | None = None) -> None:
        self._watch: dict[CodeType, str] = {item.code: item.ref for item in (watch or [])}
        self._counts: dict[str, int] = {}
        self._code_counts: dict[int, int] = {}
        self._watch_events: list[WatchEvent] = []
        self._seq = 0
        self._old_sys: Any = None
        self._old_thread: Any = None
        self._installed = False
        self.calibrated = False
        self.event_count = 0

    def __enter__(self) -> CallTracer:
        self._reset_observations()
        self._old_sys = sys.getprofile()
        getter = getattr(threading, "getprofile", None)
        self._old_thread = getter() if getter is not None else None
        threading.setprofile(self._profile)
        sys.setprofile(self._profile)
        self._installed = True
        self._calibrate()
        self._reset_observations()
        return self

    def __exit__(self, *exc: object) -> None:
        if self._installed:
            sys.setprofile(self._old_sys)
            threading.setprofile(self._old_thread)
            self._installed = False

    def _reset_observations(self) -> None:
        self._counts = {}
        self._code_counts = {}
        self._watch_events = []
        self._seq = 0
        self.event_count = 0

    def _calibrate(self) -> None:
        hook = CallTracer.calibration_hook
        before = self._code_counts.get(id(realpath_trace_sentinel.__code__), 0)
        if hook is None:
            realpath_trace_sentinel()
        else:
            hook()
        after = self._code_counts.get(id(realpath_trace_sentinel.__code__), 0)
        if after <= before:
            raise TraceError(
                "REALPATH TRACE ERROR\n\n"
                "Runtime tracer calibration failed.\n"
                "No invariant verdict was produced."
            )
        self.calibrated = True

    def _profile(self, frame: FrameType, event: str, arg: Any) -> None:
        if event != "call":
            return
        code = frame.f_code
        if code.co_filename == _TRACER_FILENAME:
            return
        self._seq += 1
        self.event_count = self._seq
        self._code_counts[id(code)] = self._code_counts.get(id(code), 0) + 1
        identity = call_identity(frame)
        self._counts[identity] = self._counts.get(identity, 0) + 1
        ref = self._watch.get(code)
        if ref is not None:
            self._watch_events.append(WatchEvent(index=self._seq, ref=ref, identity=identity))

    def count(self, pattern: str) -> int:
        return sum(
            n for identity, n in self._counts.items() if matches_call(identity, pattern)
        )

    def count_resolved(self, target: ResolvedTarget) -> int:
        return self._code_counts.get(id(target.code), 0)

    def first_last_index(self, ref: str) -> tuple[int | None, int | None]:
        hits = [item.index for item in self._watch_events if item.ref == ref]
        if not hits:
            return None, None
        return hits[0], hits[-1]

    @property
    def counts(self) -> dict[str, int]:
        return dict(self._counts)

    @property
    def watch_events(self) -> list[WatchEvent]:
        return list(self._watch_events)


class TraceSnapshot:
    """Call evidence collected from a local server child process."""

    def __init__(self, payload: dict[str, Any]) -> None:
        self.calibrated = bool(payload.get("calibrated"))
        self.event_count = int(payload.get("event_count") or 0)
        self._ref_counts = {
            str(key): int(value) for key, value in dict(payload.get("counts") or {}).items()
        }
        self.watch_events = [
            WatchEvent(
                index=int(item["index"]),
                ref=str(item["ref"]),
                identity=str(item.get("identity", "")),
            )
            for item in payload.get("events") or []
        ]
        self.counts: dict[str, int] = {}

    def count_resolved(self, target: ResolvedTarget) -> int:
        return self._ref_counts.get(target.ref, 0)

    def first_last_index(self, ref: str) -> tuple[int | None, int | None]:
        hits = [item.index for item in self.watch_events if item.ref == ref]
        if not hits:
            return None, None
        return hits[0], hits[-1]

