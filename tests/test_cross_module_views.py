"""Regression coverage for cross-module pybind11 view types (issue #190)."""

import ast
import logging
import types

import pytest

from pybind11_stubgen import CLIArgs, arg_parser, stub_parser_from_args
from pybind11_stubgen.printer import Printer
from pybind11_stubgen.structs import QualifiedName


def _find_pybind11_view(module: types.ModuleType, name: str) -> type:
    if hasattr(module, name):
        return getattr(module, name)
    prefix = f"{name}["
    for attr in dir(module):
        if attr.startswith(prefix) and attr.endswith("]"):
            return getattr(module, attr)
    raise AssertionError(f"Could not find pybind11 view {name} in {module.__name__}")


def _parse_and_print(module: types.ModuleType):
    parser = stub_parser_from_args(
        arg_parser().parse_args([module.__name__], namespace=CLIArgs())
    )
    errors: list[str] = []

    class CaptureHandler(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            if record.levelno >= logging.ERROR:
                errors.append(record.getMessage())

    logger = logging.getLogger("pybind11_stubgen")
    handler = CaptureHandler()
    logger.addHandler(handler)
    try:
        parsed = parser.handle_module(QualifiedName.from_str(module.__name__), module)
        parser.finalize()
    finally:
        logger.removeHandler(handler)

    assert parsed is not None
    stub = "\n".join(Printer(invalid_expr_as_ellipses=True).print_module(parsed))
    ast.parse(stub)
    return stub, errors


def test_cross_module_bracketed_pybind11_views(monkeypatch):
    from demo._bindings import stl_bind

    pkg_name = "_cross_view_bracketed_pkg"
    pkg = types.ModuleType(pkg_name)
    mod_a = types.ModuleType(f"{pkg_name}.module_a")
    mod_b = types.ModuleType(f"{pkg_name}.module_b")
    monkeypatch.setitem(__import__("sys").modules, pkg.__name__, pkg)
    monkeypatch.setitem(__import__("sys").modules, mod_a.__name__, mod_a)
    monkeypatch.setitem(__import__("sys").modules, mod_b.__name__, mod_b)
    pkg.module_a = mod_a
    pkg.module_b = mod_b

    mod_a.MyKeyA = type("MyKeyA", (), {"__module__": mod_a.__name__})
    mod_a.__dict__[f"KeysView[{mod_a.__name__}.MyKeyA]"] = _find_pybind11_view(
        stl_bind, "KeysView"
    )
    mod_a.__dict__["ValuesView[int]"] = _find_pybind11_view(stl_bind, "ValuesView")
    mod_a.__dict__[f"ItemsView[{mod_a.__name__}.MyKeyA, int]"] = _find_pybind11_view(
        stl_bind, "ItemsView"
    )

    class MapAToBool:
        def keys(*args, **kwargs):
            pass

        def values(*args, **kwargs):
            pass

        def items(*args, **kwargs):
            pass

        def maybe_keys(*args, **kwargs):
            pass

    MapAToBool.__module__ = mod_b.__name__
    MapAToBool.keys.__doc__ = (
        f"keys(self: {mod_b.__name__}.MapAToBool) -> "
        f"{mod_a.__name__}.KeysView[{mod_a.__name__}.MyKeyA]\n"
    )
    MapAToBool.values.__doc__ = (
        f"values(self: {mod_b.__name__}.MapAToBool) -> "
        f"{mod_a.__name__}.ValuesView[bool]\n"
    )
    MapAToBool.items.__doc__ = (
        f"items(self: {mod_b.__name__}.MapAToBool) -> "
        f"{mod_a.__name__}.ItemsView[{mod_a.__name__}.MyKeyA, bool]\n"
    )
    MapAToBool.maybe_keys.__doc__ = (
        f"maybe_keys(self: {mod_b.__name__}.MapAToBool) -> "
        f"typing.Optional[{mod_a.__name__}.KeysView[{mod_a.__name__}.MyKeyA]]\n"
    )
    mod_b.MapAToBool = MapAToBool

    stub, errors = _parse_and_print(mod_b)

    assert errors == []
    assert "import typing" in stub
    assert f"import {mod_a.__name__}" in stub
    assert f"def keys(self) -> typing.KeysView[{mod_a.__name__}.MyKeyA]:" in stub
    assert "def values(self) -> typing.ValuesView[bool]:" in stub
    assert (
        f"def items(self) -> typing.ItemsView[{mod_a.__name__}.MyKeyA, bool]:" in stub
    )
    assert (
        f"def maybe_keys(self) -> typing.KeysView[{mod_a.__name__}.MyKeyA] | None:"
        in stub
    )


def test_cross_module_unbracketed_pybind11_views(monkeypatch):
    from demo._bindings import stl_bind

    if not hasattr(stl_bind, "KeysView"):
        pytest.skip("unbracketed view classes require pybind11 >= 2.13")

    mod_b = types.ModuleType("_cross_view_unbracketed_b")
    monkeypatch.setitem(__import__("sys").modules, mod_b.__name__, mod_b)

    class MapB:
        def keys(*args, **kwargs):
            pass

        def values(*args, **kwargs):
            pass

        def items(*args, **kwargs):
            pass

    MapB.__module__ = mod_b.__name__
    MapB.keys.__doc__ = (
        f"keys(self: {mod_b.__name__}.MapB) -> demo._bindings.stl_bind.KeysView\n"
    )
    MapB.values.__doc__ = (
        f"values(self: {mod_b.__name__}.MapB) -> demo._bindings.stl_bind.ValuesView\n"
    )
    MapB.items.__doc__ = (
        f"items(self: {mod_b.__name__}.MapB) -> demo._bindings.stl_bind.ItemsView\n"
    )
    mod_b.MapB = MapB

    stub, errors = _parse_and_print(mod_b)

    assert errors == []
    assert "import typing" in stub
    assert "import demo._bindings.stl_bind" not in stub
    assert "def keys(self) -> typing.KeysView:" in stub
    assert "def values(self) -> typing.ValuesView:" in stub
    assert "def items(self) -> typing.ItemsView:" in stub


def test_cross_module_non_pybind11_views_preserved(monkeypatch):
    mod_user = types.ModuleType("_cross_view_user_mod")
    mod_py_bracketed = types.ModuleType("_cross_view_py_bracketed_mod")
    mod_consumer = types.ModuleType("_cross_view_consumer_mod")
    monkeypatch.setitem(__import__("sys").modules, mod_user.__name__, mod_user)
    monkeypatch.setitem(
        __import__("sys").modules, mod_py_bracketed.__name__, mod_py_bracketed
    )
    monkeypatch.setitem(__import__("sys").modules, mod_consumer.__name__, mod_consumer)

    mod_user.KeysView = type("KeysView", (), {"__module__": mod_user.__name__})
    mod_py_bracketed.__dict__["KeysView[int]"] = type("FakeView", (), {})

    def user_view(*args, **kwargs):
        pass

    def abc_view(*args, **kwargs):
        pass

    def py_bracketed(*args, **kwargs):
        pass

    def missing_mod(*args, **kwargs):
        pass

    user_view.__doc__ = f"user_view() -> {mod_user.__name__}.KeysView\n"
    abc_view.__doc__ = "abc_view() -> collections.abc.KeysView\n"
    py_bracketed.__doc__ = (
        f"py_bracketed() -> {mod_py_bracketed.__name__}.KeysView[int]\n"
    )
    missing_mod.__doc__ = "missing_mod() -> _no_such_cross_view_mod.KeysView\n"
    for fn in (user_view, abc_view, py_bracketed, missing_mod):
        fn.__module__ = mod_consumer.__name__
    mod_consumer.user_view = user_view
    mod_consumer.abc_view = abc_view
    mod_consumer.py_bracketed = py_bracketed
    mod_consumer.missing_mod = missing_mod

    stub, errors = _parse_and_print(mod_consumer)

    assert f"def user_view() -> {mod_user.__name__}.KeysView:" in stub
    assert "def abc_view() -> collections.abc.KeysView:" in stub
    assert f"import {mod_user.__name__}" in stub
    assert "import collections.abc" in stub
    assert any(
        f"Can't find/import '{mod_py_bracketed.__name__}.KeysView'" in err
        for err in errors
    )
    assert any(
        "Can't find/import '_no_such_cross_view_mod.KeysView'" in err for err in errors
    )
