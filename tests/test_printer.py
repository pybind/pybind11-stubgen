import ast

import pytest

from pybind11_stubgen.printer import Printer
from pybind11_stubgen.structs import Argument, Function, Identifier


@pytest.mark.parametrize(
    ("flags", "signature"),
    [
        ([], ""),
        ([{}], "a"),
        ([{"pos_only": True}], "a, /"),
        ([{"pos_only": True}, {"pos_only": True}], "a, b, /"),
        ([{"pos_only": True}, {}], "a, /, b"),
        ([{"pos_only": True}, {"kw_only": True}], "a, /, *, b"),
        ([{"variadic": True}, {"kw_variadic": True}], "*a, **b"),
    ],
)
def test_function_argument_markers(flags, signature):
    function = Function(
        name=Identifier("f"),
        args=[
            Argument(name=Identifier(name), **options)
            for name, options in zip("ab", flags)
        ],
    )
    lines = Printer(invalid_expr_as_ellipses=True).print_function(function)
    assert lines[0] == f"def f({signature}):"
    ast.parse("\n".join(lines))
