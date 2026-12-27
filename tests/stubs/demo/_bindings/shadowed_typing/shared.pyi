from __future__ import annotations

import typing

__all__: list[str] = [
    "List",
    "Sequence",
    "Union",
    "accept_list",
    "get_list_of_sequence",
    "get_optional_list",
    "get_sequence",
    "get_sequence_or_union",
]

class Sequence:
    def __init__(self, arg0: str) -> None: ...

class Union:
    def __init__(self, arg0: Sequence) -> None: ...

class List:
    def __init__(self) -> None: ...

def accept_list(arg0: List) -> None: ...
def get_list_of_sequence() -> list[Sequence]: ...
def get_optional_list() -> List | None: ...
def get_sequence() -> Sequence: ...
def get_sequence_or_union() -> Sequence | Union: ...
