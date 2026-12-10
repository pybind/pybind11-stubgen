"""Regression coverage for class introspection failures (issue #232)."""

import logging
import types

import pytest

from pybind11_stubgen import CLIArgs, arg_parser, stub_parser_from_args
from pybind11_stubgen.structs import QualifiedName


@pytest.mark.parametrize("ignore_errors", [False, True])
def test_descriptor_type_error_keeps_healthy_sibling(ignore_errors, caplog):
    # Boost.Python can raise this when a descriptor exposes an unregistered
    # C++ type. Use a real descriptor, not a mocked introspection function.
    module = types.ModuleType("_inspection_test")
    exec(
        '''
class Broken:
    class Descriptor:
        def __get__(self, instance, owner):
            raise TypeError("No Python class registered for C++ class fingerprint")
    value = Descriptor()

class Healthy:
    answer = 42
''',
        module.__dict__,
    )
    argv = [module.__name__]
    if ignore_errors:
        argv.append("--ignore-all-errors")
    parser = stub_parser_from_args(arg_parser().parse_args(argv, namespace=CLIArgs()))

    with caplog.at_level(logging.ERROR, logger="pybind11_stubgen"):
        result = parser.handle_module(QualifiedName.from_str(module.__name__), module)
        parser.finalize()

    assert result is not None
    classes = {cls.name: cls for cls in result.classes}
    assert "Broken" in classes
    answer = next(
        field.attribute
        for field in classes["Healthy"].fields
        if field.attribute.name == "answer"
    )
    assert answer.value.repr == "42"
    if ignore_errors:
        assert caplog.record_tuples == []
    else:
        assert caplog.record_tuples == [
            (
                "pybind11_stubgen",
                logging.ERROR,
                "In _inspection_test.Broken : Can't get members of type "
                "<class '_inspection_test.Broken'> at _inspection_test.Broken: "
                "No Python class registered for C++ class fingerprint",
            )
        ]
