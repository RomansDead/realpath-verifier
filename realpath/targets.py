from __future__ import annotations

import importlib
import inspect
from dataclasses import dataclass
from types import CodeType, FunctionType, ModuleType
from typing import Any

from realpath.errors import TargetError


@dataclass(frozen=True)
class ResolvedTarget:
    ref: str
    code: CodeType
    module: str
    qualname: str
    filename: str
    first_lineno: int


def _split_ref(ref: str) -> tuple[str, str]:
    raw = ref.strip()
    if ":" not in raw:
        raise TargetError(
            "TARGET RESOLUTION ERROR\n\n"
            f"Could not resolve:\n{ref}\n\n"
            'Expected "module.path:callable" or "module.path:Class.method".'
        )
    module_name, _, attr = raw.partition(":")
    if not module_name or not attr:
        raise TargetError(
            "TARGET RESOLUTION ERROR\n\n"
            f"Could not resolve:\n{ref}"
        )
    return module_name, attr


def _unwrap_callable(obj: Any, ref: str) -> Any:
    if isinstance(obj, (staticmethod, classmethod)):
        obj = obj.__func__
    obj = inspect.unwrap(obj)
    if isinstance(obj, FunctionType):
        return obj
    call = getattr(obj, "__call__", None)
    if isinstance(obj, type):
        raise TargetError(
            "TARGET RESOLUTION ERROR\n\n"
            f"Could not resolve:\n{ref}\n\n"
            "Loaded object is a class, not a traceable function or method."
        )
    if callable(obj) and call is not None and isinstance(inspect.unwrap(call), FunctionType):
        return inspect.unwrap(call)
    return obj


def resolve_target(ref: str) -> ResolvedTarget:
    """Resolve a configured target to a Python code object before tracing.

    A missing or untraceable target is an ERROR, not a zero-count FAIL.
    """
    if "*" in ref:
        module_name, _ = _split_ref(ref)
        try:
            importlib.import_module(module_name)
        except ImportError as exc:
            raise TargetError(
                "TARGET RESOLUTION ERROR\n\n"
                f"Could not resolve:\n{ref}\n\n"
                f'Wildcard module "{module_name}" could not be imported.'
            ) from exc
        raise TargetError(
            "TARGET RESOLUTION ERROR\n\n"
            f"Could not resolve:\n{ref}\n\n"
            "Wildcard targets are not resolved to a single code object. "
            "Use an exact module:function or module:Class.method reference."
        )
    module_name, attr_path = _split_ref(ref)
    try:
        module = importlib.import_module(module_name)
    except ImportError as exc:
        raise TargetError(
            "TARGET RESOLUTION ERROR\n\n"
            f"Could not resolve:\n{ref}"
        ) from exc
    obj: Any = module
    for part in attr_path.split("."):
        try:
            obj = getattr(obj, part)
        except AttributeError as exc:
            raise TargetError(
                "TARGET RESOLUTION ERROR\n\n"
                f"Could not resolve:\n{ref}"
            ) from exc
    func = _unwrap_callable(obj, ref)
    code = getattr(func, "__code__", None)
    if not isinstance(code, CodeType):
        raise TargetError(
            "TARGET RESOLUTION ERROR\n\n"
            f"Could not resolve:\n{ref}\n\n"
            "Target is not a traceable Python callable with a code object "
            "(builtins and C extensions are unsupported)."
        )
    module_label = getattr(func, "__module__", None) or getattr(module, "__name__", module_name)
    qualname = getattr(func, "__qualname__", getattr(func, "__name__", attr_path))
    return ResolvedTarget(
        ref=ref.strip(),
        code=code,
        module=str(module_label),
        qualname=str(qualname),
        filename=str(code.co_filename),
        first_lineno=int(code.co_firstlineno),
    )


def resolve_runtime_refs(refs: list[str]) -> dict[str, ResolvedTarget]:
    unique: list[str] = []
    seen: set[str] = set()
    for ref in refs:
        if ref not in seen:
            unique.append(ref)
            seen.add(ref)
    return {ref: resolve_target(ref) for ref in unique}


def is_module(obj: object) -> bool:
    return isinstance(obj, ModuleType)
