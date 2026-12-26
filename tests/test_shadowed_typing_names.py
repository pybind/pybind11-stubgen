"""Regression tests for custom classes shadowing typing names (issue #241)."""

import sys
import types

from pybind11_stubgen import CLIArgs, arg_parser, stub_parser_from_args
from pybind11_stubgen.printer import Printer
from pybind11_stubgen.structs import QualifiedName


def _render_module(module: types.ModuleType) -> str:
    parser = stub_parser_from_args(
        arg_parser().parse_args([module.__name__], namespace=CLIArgs())
    )
    parsed = parser.handle_module(QualifiedName.from_str(module.__name__), module)
    assert parsed is not None
    parser.finalize()
    printer = Printer(invalid_expr_as_ellipses=True)
    return "\n".join(printer.print_module(parsed))


def test_custom_classes_shadowing_typing_names(monkeypatch):
    module = types.ModuleType("_shadow_sandbox")
    exec(
        """
class Sequence:
    def __init__(*args, **kwargs):
        pass
    __init__.__doc__ = "__init__(self: _shadow_sandbox.Sequence, x: int) -> None"

class Union:
    def __init__(*args, **kwargs):
        pass
    __init__.__doc__ = (
        "__init__(self: _shadow_sandbox.Union, seq: _shadow_sandbox.Sequence) -> None"
    )

class List:
    def __init__(*args, **kwargs):
        pass
    __init__.__doc__ = "__init__(self: _shadow_sandbox.List) -> None"

def make_sequence(*args, **kwargs):
    pass
make_sequence.__doc__ = (
    "make_sequence(items: _shadow_sandbox.List) -> _shadow_sandbox.Sequence"
)
""",
        module.__dict__,
    )
    monkeypatch.setitem(sys.modules, module.__name__, module)

    stub = _render_module(module)
    assert "import typing" not in stub
    assert "def __init__(self, x: int) -> None:" in stub
    assert "def __init__(self, seq: Sequence) -> None:" in stub
    assert "def __init__(self) -> None:" in stub
    assert "def make_sequence(items: List) -> Sequence:" in stub


def test_nested_and_unqualified_typing_annotations(monkeypatch):
    module = types.ModuleType("_shadow_nested")
    exec(
        """
class Sequence:
    pass

class Union:
    pass

class List:
    pass

def mix_legacy_and_local(*args, **kwargs):
    pass
mix_legacy_and_local.__doc__ = (
    "mix_legacy_and_local("
    "a: List[_shadow_nested.Sequence], "
    "b: Union[_shadow_nested.Sequence, _shadow_nested.Union], "
    "c: Optional[_shadow_nested.List], "
    "d: Sequence[int]"
    ") -> _shadow_nested.Sequence | None"
)

def runtime_generic(items: list[Sequence]) -> dict[str, List]:
    pass
""",
        module.__dict__,
    )
    monkeypatch.setitem(sys.modules, module.__name__, module)

    stub = _render_module(module)
    assert (
        "def mix_legacy_and_local("
        "a: list[Sequence], "
        "b: Sequence | Union, "
        "c: List | None, "
        "d: typing.Sequence[int]"
        ") -> Sequence | None:" in stub
    )
    assert "def runtime_generic(items: list[Sequence]) -> dict[str, List]:" in stub


def test_filtered_pybind11_view_classes_still_map_to_typing(monkeypatch):
    module = types.ModuleType("_shadow_views")
    exec(
        """
class KeysView:
    pass

class ValuesView:
    pass

class ItemsView:
    pass

class Sequence:
    pass

class Map:
    def keys(*args, **kwargs):
        pass
    keys.__doc__ = "keys(self: _shadow_views.Map) -> _shadow_views.KeysView[str]"

    def values(*args, **kwargs):
        pass
    values.__doc__ = (
        "values(self: _shadow_views.Map) -> "
        "_shadow_views.ValuesView[_shadow_views.Sequence]"
    )

    def items(*args, **kwargs):
        pass
    items.__doc__ = "items(self: _shadow_views.Map) -> _shadow_views.ItemsView"
""",
        module.__dict__,
    )
    monkeypatch.setitem(sys.modules, module.__name__, module)

    stub = _render_module(module)
    assert "class KeysView" not in stub
    assert "class ValuesView" not in stub
    assert "class ItemsView" not in stub
    assert "def keys(self) -> typing.KeysView[str]:" in stub
    assert "def values(self) -> typing.ValuesView[Sequence]:" in stub
    assert "def items(self) -> typing.ItemsView:" in stub


def test_foreign_module_class_shadowing_typing_name(monkeypatch):
    foreign = types.ModuleType("_shadow_foreign_dep")
    exec("class Sequence:\n    pass\n", foreign.__dict__)
    monkeypatch.setitem(sys.modules, foreign.__name__, foreign)

    module = types.ModuleType("_shadow_foreign_user")
    exec(
        """
def consume(*args, **kwargs):
    pass
consume.__doc__ = "consume(seq: _shadow_foreign_dep.Sequence) -> None"
""",
        module.__dict__,
    )
    monkeypatch.setitem(sys.modules, module.__name__, module)

    stub = _render_module(module)
    assert "import _shadow_foreign_dep" in stub
    assert "def consume(seq: _shadow_foreign_dep.Sequence) -> None:" in stub
