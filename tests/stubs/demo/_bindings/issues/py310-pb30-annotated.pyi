from __future__ import annotations

import typing

__all__: list[str] = [
    "backslashes_should_be_escaped",
    "invalid_args",
    "invalid_return",
    "issue_51_catastrophic_regex",
    "issue_73_utf8_doc_chars",
    "issue_274_docstring_leading_newline",
    "overloaded",
    "prose",
    "time_ns",
    "typed",
    "untyped",
]

def backslashes_should_be_escaped() -> None:
    """
    \\brief A brief description of this function.

    A detailed description of this function.

    Here's some reStructuredText: :math:`x = [x, y, \\theta]^T`
    """

def invalid_args(value):
    """
    invalid_args([x]) -> int
    """

def invalid_return(value):
    """
    invalid_return(x) -> floating-point number
    """

def issue_274_docstring_leading_newline() -> None:
    """
    This is a docstring
    """

def issue_51_catastrophic_regex(
    arg0: typing.SupportsInt | typing.SupportsIndex,
    arg1: typing.SupportsInt | typing.SupportsIndex,
) -> None:
    """
    Use-case:
        issue_51(os.get_handle_inheritable, os.set_handle_inheritable)
    """

def issue_73_utf8_doc_chars() -> None:
    """
    Construct a Ramsete unicycle controller.

    Tuning parameter (b > 0 rad²/m²) for which larger values make

    convergence more aggressive like a proportional term.
    Tuning parameter (0 rad⁻¹ < zeta < 1 rad⁻¹) for which larger
    values provide more damping in response.
    """

@typing.overload
def overloaded(value: int, /) -> int: ...
@typing.overload
def overloaded(value: str, /) -> str: ...
def prose(value):
    """
    Return the given value.
    """

def time_ns() -> int: ...
def typed(value: int, /) -> int: ...
def untyped(value=None):
    """
    untyped(x)
    """

_cleanup: typing.Any  # value = <capsule object>
