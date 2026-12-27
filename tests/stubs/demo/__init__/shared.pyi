from __future__ import annotations

from demo._bindings import (
    aliases,
    classes,
    eigen,
    enum,
    flawed_bindings,
    functions,
    hidden_builtins,
    issues,
    methods,
    numpy,
    properties,
    shadowed_typing,
    stl,
    stl_bind,
    typing,
    values,
)

from . import _bindings, core, pure_python

__all__: list[str] = [
    "aliases",
    "classes",
    "core",
    "eigen",
    "enum",
    "flawed_bindings",
    "functions",
    "hidden_builtins",
    "issues",
    "methods",
    "numpy",
    "properties",
    "pure_python",
    "shadowed_typing",
    "stl",
    "stl_bind",
    "typing",
    "values",
    "version",
]
version: str = "0.0.0"
