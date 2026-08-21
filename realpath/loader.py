from __future__ import annotations

import importlib
from typing import Any, Callable

from realpath.config import ApplicationConfig
from realpath.errors import LoadError

ASGIApp = Callable[..., Any]


def _split_ref(ref: str) -> tuple[str, str]:
    if ":" not in ref:
        raise LoadError(
            "Application load failed:\n"
            f'Could not import "{ref}"\n'
            'Expected a reference of the form "module.path:attribute".'
        )
    module_name, _, attr = ref.partition(":")
    if not module_name or not attr:
        raise LoadError(
            "Application load failed:\n"
            f'Could not import "{ref}"\n'
            'Expected a reference of the form "module.path:attribute".'
        )
    if "." in attr:
        raise LoadError(
            "Application load failed:\n"
            f'Could not import "{ref}"\n'
            "The attribute name after ':' must be a single top-level name."
        )
    return module_name, attr


def _import_attribute(ref: str) -> Any:
    module_name, attr = _split_ref(ref)
    try:
        module = importlib.import_module(module_name)
    except ImportError as exc:
        raise LoadError(
            "Application load failed:\n"
            f'Could not import "{ref}"'
        ) from exc
    try:
        return getattr(module, attr)
    except AttributeError as exc:
        raise LoadError(
            "Application load failed:\n"
            f'Could not import "{ref}"'
        ) from exc


def _require_callable(obj: Any, ref: str, *, as_app: bool) -> ASGIApp:
    if not callable(obj):
        if as_app:
            raise LoadError(
                "Application load failed:\n"
                "Loaded object is not callable as an ASGI application."
            )
        raise LoadError(
            "Application load failed:\n"
            f'"{ref}" is not callable.'
        )
    return obj


def load_application(application: ApplicationConfig) -> ASGIApp:
    """Import an ASGI app from `application.factory` or `application.app`."""
    if application.factory:
        factory = _require_callable(
            _import_attribute(application.factory),
            application.factory,
            as_app=False,
        )
        try:
            app = factory()
        except LoadError:
            raise
        except Exception as exc:
            raise LoadError(
                "Application load failed:\n"
                f'Calling factory "{application.factory}" raised {type(exc).__name__}.'
            ) from exc
        return _require_callable(app, application.factory, as_app=True)
    assert application.app is not None
    return _require_callable(
        _import_attribute(application.app),
        application.app,
        as_app=True,
    )
