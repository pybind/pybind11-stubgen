"""Read repository-owned snapshot mappings and compare generated files."""

import difflib
import re
import subprocess
import sys
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

REPO = Path(__file__).resolve().parents[1]
NUMPY_FORMATS = ("numpy-array-wrap-with-annotated", "numpy-array-use-type-var")


def read_tree(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def check_snapshot(repo, case, kind, actual, *, update=False):
    catalog = repo / "tests/snapshot_cases.toml"
    with catalog.open("rb") as stream:
        cases = tomllib.load(stream)["cases"]
    assert case in cases, f"Unknown snapshot case {case!r} in {catalog}"
    paths = {
        name: repo / "tests" / kind / reference
        for name, reference in cases[case][kind].items()
    }
    # Read every mapped file before updating anything; missing references are errors.
    expected = {name: path.read_bytes() for name, path in paths.items()}
    missing = sorted(expected.keys() - actual.keys())
    unexpected = sorted(actual.keys() - expected.keys())
    assert not (missing or unexpected), (
        f"{case}/{kind}: Missing: {missing}; Unexpected: {unexpected}\n"
        f"Edit {catalog} explicitly when adding or removing output files."
    )
    differences = []
    for name, before in expected.items():
        after = actual[name]
        if before == after:
            continue
        if update:
            paths[name].write_bytes(after)
        else:
            differences.append(f"Changed: {name} ({paths[name]})\n")
            differences.extend(
                difflib.unified_diff(
                    before.decode("utf-8").splitlines(keepends=True),
                    after.decode("utf-8").splitlines(keepends=True),
                    fromfile=str(paths[name]),
                    tofile=f"generated/{name}",
                )
            )
    assert not differences, f"{case}/{kind}:\n" + "".join(differences)


def run_command(argv, *, cwd, expected_status=0):
    result = subprocess.run(argv, cwd=cwd, capture_output=True, timeout=300)
    assert result.returncode == expected_status, (
        f"{argv!r}: exit {result.returncode}, expected {expected_status}\n"
        f"stdout:\n{result.stdout.decode(errors='replace')}\n"
        f"stderr:\n{result.stderr.decode(errors='replace')}"
    )
    return result


def format_stubs(output, repo):
    config = (repo / ".pre-commit-config.yaml").read_text()
    version = re.search(
        r"repo: https://github.com/astral-sh/ruff-pre-commit\s+rev: v([\d.]+)",
        config,
    )
    assert version is not None, "Cannot find the Ruff pre-commit pin"
    prefix = ["uvx", "--from", f"ruff=={version[1]}", "ruff"]
    options = [
        "--config",
        str(repo / "pyproject.toml"),
        "--target-version",
        f"py{sys.version_info.major}{sys.version_info.minor}",
        "--no-cache",
        str(output),
    ]
    run_command(prefix + ["format"] + options, cwd=repo)
    run_command(prefix + ["check", "--select", "I,RUF022", "--fix"] + options, cwd=repo)


def generate_stubs(workspace, numpy_format):
    output = workspace / "output"
    run_command(
        [
            sys.executable,
            "-I",
            "-m",
            "pybind11_stubgen",
            "demo",
            "--output-dir",
            str(output),
            f"--{numpy_format}",
            r"--ignore-invalid-expressions=\(anonymous namespace\)::(Enum|Unbound)|<demo\._bindings\.flawed_bindings\..*",
            "--enum-class-locations=ConsoleForegroundColor:demo._bindings.enum",
            "--print-value-comments",
            r"--print-safe-value-reprs=Foo\(\d+\)",
            "--exit-code",
        ],
        cwd=workspace,
    )
    assert (output / "demo/__init__.pyi").is_file(), "Missing demo/__init__.pyi"
    format_stubs(output, REPO)
    actual = read_tree(output)
    assert "demo/__init__.pyi" in actual, "Normalized output lost demo/__init__.pyi"
    return actual


def generate_errors(workspace):
    output = workspace / "output"
    result = run_command(
        [
            sys.executable,
            "-I",
            "-m",
            "pybind11_stubgen",
            "demo",
            "--output-dir",
            str(output),
            "--exit-code",
        ],
        cwd=workspace,
        expected_status=1,
    )
    assert b"Traceback (most recent call last)" not in result.stderr, result.stderr
    assert b"Terminating due to previous errors" in result.stderr, result.stderr
    assert not read_tree(output), "Fatal-error run unexpectedly wrote output"
    stderr = re.sub(rb"0x[0-9A-Fa-f]+", b"0x1234abcd5678", result.stderr)
    (workspace / "demo.errors.stderr.txt").write_bytes(stderr)
    return {"demo.errors.stderr.txt": stderr}
