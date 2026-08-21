from __future__ import annotations

import pytest

from realpath.config import ApplicationConfig
from realpath.errors import LoadError
from realpath.loader import load_application


def test_loads_factory() -> None:
    app = load_application(
        ApplicationConfig(factory="tests.fixtures.payment_app.app:create_secure_app")
    )
    assert callable(app)


def test_loads_app_object() -> None:
    app = load_application(ApplicationConfig(app="tests.fixtures.payment_app.app:app"))
    assert callable(app)


def test_invalid_import_fails_clearly() -> None:
    with pytest.raises(LoadError, match='Could not import "no.such.module:create_app"'):
        load_application(ApplicationConfig(factory="no.such.module:create_app"))


def test_missing_attribute_fails_clearly() -> None:
    with pytest.raises(
        LoadError,
        match='Could not import "tests.fixtures.payment_app.app:does_not_exist"',
    ):
        load_application(
            ApplicationConfig(factory="tests.fixtures.payment_app.app:does_not_exist")
        )


def test_non_callable_app_fails_clearly() -> None:
    with pytest.raises(LoadError, match="not callable as an ASGI application"):
        load_application(
            ApplicationConfig(app="tests.fixtures.payment_app.app:NOT_CALLABLE")
        )
