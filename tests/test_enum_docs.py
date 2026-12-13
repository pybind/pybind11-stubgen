import pytest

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


def test_undocumented_entry():
    class Something:
        pass

    value = Something()
    setattr(value, "__entries", {"item": (value, None)})
    assert doc(value, "item") is None
