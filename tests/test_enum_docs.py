import pytest

from pybind11_stubgen import CLIArgs, arg_parser, stub_parser_from_args
from pybind11_stubgen.parser.mixins.parse import BaseParser
from pybind11_stubgen.structs import QualifiedName


class Parser:
    handle_attribute = BaseParser.handle_attribute
    handle_docstring = BaseParser.handle_docstring

    def handle_value(self, value):
        return None

    def handle_type(self, type_):
        return QualifiedName.from_str(type_.__name__)


def doc(value, name):
    return Parser().handle_attribute(QualifiedName.from_str(name), value).doc


def test_legacy_enum_docs():
    from demo._bindings.enum import ConsoleForegroundColor as Color
    from demo._bindings import enum

    assert doc(Color.Green, "Green") == "Green color"
    assert doc(enum.Green, "Green") == "Green color"
    assert doc(Color.Blue, "Green") is None
    assert doc(Color.Green, "alias") is None


@pytest.mark.parametrize(
    "receiver, extra, count",
    [
        ("handle", "", 1),
        ("object", "", 1),
        ("object, /", "", 1),
        ("object, /", ", verbose: bool", 2),
    ],
)
def test_legacy_enum_str_overloads(receiver, extra, count):
    from enum import Enum

    def __str__(*args, **kwargs):
        pass

    __str__.__doc__ = (
        "__str__(*args, **kwargs)\nOverloaded function.\n\n"
        f"1. __str__(self: {receiver}) -> str\n\n"
        f"2. __str__(self: enum.Enum{extra}) -> str\n\n"
        "Custom name.\n"
    )
    args = arg_parser().parse_args(["enum"], namespace=CLIArgs())
    parser = stub_parser_from_args(args)
    methods = parser.handle_class_member(
        QualifiedName.from_str("enum.Enum.__str__"), Enum, __str__
    )

    assert len(methods) == count
    assert methods[-1].function.doc == "Custom name."
    for method in methods:
        assert method.function.decorators == (["typing.overload"] if count > 1 else [])


@pytest.mark.parametrize(
    "entries",
    [
        None,
        1,
        [],
        "item",
        {"item": "description"},
        {"item": ()},
        {"item": (None,)},
        {"item": (None, "wrong")},
        {"item": {1: "wrong"}},
    ],
)
def test_unrelated_entries(entries):
    class Something:
        pass

    value = Something()
    setattr(value, "__entries", entries)
    assert doc(value, "item") is None


def test_native_enum_docs():
    from demo._bindings import enum

    if not hasattr(enum, "NativeColor"):
        pytest.skip("native_enum requires pybind11 3")
    Color = enum.NativeColor
    assert doc(Color.Red, "Red") == "Red color"
    assert doc(Color.RedAlias, "RedAlias") == "Red color"
    assert doc(enum.NativeRed, "NativeRed") == "Red color"
    assert doc(enum.NativeBlue, "Red") == "Blue color"
    assert doc(Color.Undocumented, "Undocumented") is None


def test_python_enum_does_not_inherit_class_doc():
    from enum import Enum

    class Color(Enum):
        """Class documentation, not member documentation."""

        Red = 1

    assert doc(Color.Red, "Red") is None
    Color.Red.__doc__ = "Red color"
    assert doc(Color.Red, "alias") == "Red color"


def test_undocumented_entry():
    class Something:
        pass

    value = Something()
    setattr(value, "__entries", {"item": (value, None)})
    assert doc(value, "item") is None
