import ast
import subprocess
import sys
from importlib.metadata import version

import pytest
from snapshot_helpers import REPO, check_snapshot, format_stubs, read_tree


def run_cli(tmp_path, module, *options):
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-m",
            "pybind11_stubgen",
            module,
            "-o",
            str(tmp_path / "stubs"),
            *options,
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert "Traceback" not in result.stderr, result.stderr
    return result


def test_numpy_default(tmp_path, pytestconfig):
    result = run_cli(tmp_path, "demo._bindings.numpy", "--exit-code")
    assert result.returncode == 0, result.stderr
    assert not result.stderr

    output = tmp_path / "stubs"
    format_stubs(output, REPO)
    major = version("pybind11").split(".")[0]
    check_snapshot(
        REPO,
        f"pybind11-v{major}-numpy-default",
        "stubs",
        read_tree(output),
        update=pytestconfig.getoption("update_snapshots"),
    )


@pytest.mark.parametrize(
    "option",
    [
        "--numpy-array-wrap-with-annotated",
        "--numpy-array-remove-parameters",
        "--numpy-array-use-type-var",
    ],
)
def test_numpy_cli_flags(tmp_path, option):
    result = run_cli(tmp_path, "demo._bindings.numpy", option, "--exit-code")
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    files = list((tmp_path / "stubs").rglob("*.pyi"))
    assert files
    source = "\n".join(path.read_text() for path in files)
    ast.parse(source)
    assert "def get_ndarray_float64" in source
    # Pybind11 3 emits NDArray annotations, which these legacy-array flags
    # intentionally leave unchanged.
    assert "numpy.ndarray" in source or "numpy.typing.NDArray" in source
    if "numpy.typing.NDArray" not in source:
        if option == "--numpy-array-remove-parameters":
            assert "numpy.ndarray[" not in source
            assert "typing.Annotated[numpy.ndarray" not in source
        elif option == "--numpy-array-wrap-with-annotated":
            assert "typing.Annotated[numpy.ndarray, numpy.float64]" in source
        else:
            assert "numpy.ndarray[typing.Any, numpy.dtype[numpy.float64]]" in source


def test_explicit_module_location(tmp_path):
    location = tmp_path / "external_module.py"
    location.write_text("def answer() -> int:\n    return 42\n")
    result = run_cli(
        tmp_path, "external_module", "--location", str(location), "--exit-code"
    )
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    source = (tmp_path / "stubs" / "external_module.pyi").read_text()
    ast.parse(source)
    assert "def answer() -> int:" in source


def test_enum_members_are_assignments(tmp_path):
    location = tmp_path / "enum_module.py"
    location.write_text(
        "import enum\n\n\n"
        "class Color(enum.Enum):\n"
        "    RED = 1\n"
        "    OPAQUE = object()\n\n\n"
        "Color.default = Color.RED\n"
    )
    result = run_cli(
        tmp_path, "enum_module", "--location", str(location), "--exit-code"
    )
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    source = (tmp_path / "stubs" / "enum_module.pyi").read_text()
    assert "    RED = 1\n" in source
    assert "    OPAQUE = ...\n" in source
    assert "    default: typing.ClassVar[Color]\n" in source


def test_omit_attribute_values(tmp_path):
    location = tmp_path / "metadata.py"
    location.write_text(
        "built = 'volatile'\nversion = 3\nclass Info:\n    built = 'stable'\n"
    )
    result = run_cli(
        tmp_path,
        "metadata",
        "--location",
        str(location),
        "--omit-attribute-values",
        "^built$",
        "--print-value-comments",
    )
    assert result.returncode == 0, result.stderr
    source = (tmp_path / "stubs" / "metadata.pyi").read_text()
    ast.parse(source)
    assert "built: str" in source.splitlines()
    assert "volatile" not in source
    assert "version: int = 3" in source
    assert "    built: typing.ClassVar[str] = 'stable'" in source


def test_omit_attribute_values_preserves_dunder_all(tmp_path):
    location = tmp_path / "metadata.py"
    location.write_text("version = 3\n")
    result = run_cli(
        tmp_path,
        "metadata",
        "--location",
        str(location),
        "--omit-attribute-values",
        ".*",
    )
    assert result.returncode == 0, result.stderr
    source = (tmp_path / "stubs" / "metadata.pyi").read_text()
    assert "version: int" in source.splitlines()
    assert "__all__: list[str] = ['version']" in source


def test_location_requires_one_module(tmp_path):
    location = tmp_path / "external_module.py"
    location.write_text("")
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-m",
            "pybind11_stubgen",
            "--location",
            str(location),
            "first",
            "second",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "--location requires exactly one module" in result.stderr
    assert not (tmp_path / "stubs").exists()


def test_location_missing_file(tmp_path):
    result = run_cli(tmp_path, "missing", "--location", str(tmp_path / "missing.py"))
    assert result.returncode == 2
    assert "does not exist" in result.stderr


def test_dry_run(tmp_path):
    result = run_cli(tmp_path, "demo._bindings.numpy", "--dry-run", "--exit-code")
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    assert not (tmp_path / "stubs").exists()


@pytest.mark.parametrize("print_raw", [False, True])
def test_print_invalid_expressions(tmp_path, print_raw):
    options = ["--print-invalid-expressions-as-is"] if print_raw else []
    result = run_cli(tmp_path, "demo._bindings.flawed_bindings", *options)
    # Without --exit-code, diagnostics do not prevent writing partial stubs.
    assert result.returncode == 0, result.stderr
    assert "Invalid expression" in result.stderr
    files = list((tmp_path / "stubs").rglob("*.pyi"))
    assert files
    source = "\n".join(path.read_text() for path in files)
    assert ("(anonymous namespace)::Unbound" in source) == print_raw
    if not print_raw:
        ast.parse(source)
