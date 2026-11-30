from __future__ import annotations

import difflib
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

Snapshot = dict[str, bytes]


class HarnessError(AssertionError):
    """An actionable test-harness or comparison failure."""


def relative_file(name: str) -> Path:
    path = PurePosixPath(name)
    if (
        not name
        or not path.parts
        or path.is_absolute()
        or ".." in path.parts
        or "\\" in name
        or path.as_posix() != name
    ):
        raise HarnessError(f"Unsafe snapshot name: {name!r}")
    return Path(*path.parts)


def read_tree(root: Path) -> Snapshot:
    if root.is_symlink():
        raise HarnessError(f"Unexpected symlink: {root}")
    if not root.exists():
        return {}
    if not root.is_dir():
        raise HarnessError(f"Expected directory: {root}")
    result = {}
    pending = [root]
    while pending:
        directory = pending.pop()
        try:
            with os.scandir(directory) as entries:
                paths = sorted(directory / entry.name for entry in entries)
        except OSError as error:
            raise HarnessError(f"Unable to scan directory: {directory}") from error
        for path in paths:
            if path.is_symlink():
                raise HarnessError(f"Unexpected symlink: {path}")
            if path.is_file():
                result[path.relative_to(root).as_posix()] = path.read_bytes()
            elif path.is_dir():
                pending.append(path)
            else:
                raise HarnessError(f"Unexpected filesystem entry: {path}")
    return result


def diff_tree(expected: Snapshot, actual: Snapshot) -> str:
    differences = []
    for name in sorted(expected.keys() | actual.keys()):
        if name in expected and name in actual and expected[name] == actual[name]:
            continue
        kind = (
            "Missing"
            if name not in actual
            else "Unexpected"
            if name not in expected
            else "Changed"
        )
        differences.append(f"{kind}: {name}\n")
        before = expected.get(name, b"").decode("utf-8", errors="backslashreplace")
        after = actual.get(name, b"").decode("utf-8", errors="backslashreplace")
        differences.extend(
            difflib.unified_diff(
                before.splitlines(keepends=True),
                after.splitlines(keepends=True),
                fromfile=f"expected/{name}",
                tofile=f"actual/{name}",
            )
        )
    return "".join(differences)


class SnapshotMismatch(HarnessError):
    """Generated output differs from its reference."""


def run_command(
    argv: list[str],
    *,
    cwd: Path,
    expected_status: int = 0,
) -> subprocess.CompletedProcess[bytes]:
    result = None
    stdout = stderr = b""
    problem = None
    try:
        result = subprocess.run(
            argv, cwd=cwd, capture_output=True, timeout=300, check=False
        )
        stdout, stderr = result.stdout, result.stderr
        if result.returncode != expected_status:
            problem = f"exit {result.returncode}, expected {expected_status}"
    except subprocess.TimeoutExpired as error:
        stdout, stderr = error.stdout or b"", error.stderr or b""
        problem = "timed out after 300 seconds"
    except OSError as error:
        problem = str(error)
    if problem is not None:
        raise HarnessError(
            f"{argv!r}: {problem}\nCwd: {cwd}\n"
            f"stdout:\n{stdout.decode('utf-8', errors='replace')}\n"
            f"stderr:\n{stderr.decode('utf-8', errors='replace')}"
        )
    assert result is not None
    return result


def normalize_stderr(stderr: bytes) -> bytes:
    return re.sub(rb"0x[0-9A-Fa-f]+", b"0x1234abcd5678", stderr)


def validate_error_run(
    result: subprocess.CompletedProcess[bytes], output: Path
) -> bytes:
    if result.returncode != 1:
        raise HarnessError(f"Expected fatal-error exit 1, got {result.returncode}")
    if b"Traceback (most recent call last)" in result.stderr:
        raise HarnessError("Unexpected Python traceback in fatal-error run")
    if b"Terminating due to previous errors" not in result.stderr:
        raise HarnessError("Missing fatal-diagnostic termination marker")
    if read_tree(output):
        raise HarnessError("Fatal-error run unexpectedly wrote output")
    return normalize_stderr(result.stderr)


def ruff_version(repo: Path) -> str:
    text = (repo / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    blocks = re.split(r"(?m)^\s*-\s+repo:\s*", text)[1:]
    blocks = [
        block
        for block in blocks
        if block.splitlines()[0].strip().strip("\"'")
        == "https://github.com/astral-sh/ruff-pre-commit"
    ]
    if len(blocks) != 1:
        raise HarnessError("Cannot identify the Ruff pre-commit pin")
    match = re.search(r"""(?m)^\s*rev:\s*["']?v?(\d+\.\d+\.\d+)["']?\s*$""", blocks[0])
    if match is None:
        raise HarnessError("Cannot resolve the Ruff pre-commit version")
    return match.group(1)


def format_stubs(
    output: Path,
    repo: Path,
    python_version: tuple[int, int],
) -> None:
    prefix = ["uvx", "--from", f"ruff=={ruff_version(repo)}", "ruff"]
    options = [
        "--config",
        str(repo / "pyproject.toml"),
        "--target-version",
        f"py{python_version[0]}{python_version[1]}",
        "--no-cache",
        str(output),
    ]
    # Preserve repository-root first-party import discovery with explicit config.
    run_command(prefix + ["format"] + options, cwd=repo)
    run_command(
        prefix + ["check", "--select", "I,RUF022", "--fix"] + options,
        cwd=repo,
    )


@contextmanager
def diagnostics(
    workspace: Path,
    *,
    artifacts: Path | None,
    reference_roots: tuple[Path, ...],
    case_id: str,
    check_name: str,
    expected: Path,
    reference_details: str = "",
) -> Iterator[None]:
    workspace = workspace.resolve()
    for root in reference_roots:
        root = root.resolve()
        if workspace.is_relative_to(root) or root.is_relative_to(workspace):
            raise HarnessError("Working workspace overlaps a reference tree")
    artifact_parent = None
    for component in (case_id, check_name):
        if len(relative_file(component).parts) != 1:
            raise HarnessError(f"Invalid artifact identifier: {component}")
    if artifacts is not None:
        base = artifacts.resolve()
        artifact_parent = (base / case_id / check_name).resolve()
        if not artifact_parent.is_relative_to(base):
            raise HarnessError("Artifact identifiers escape their destination")
        for candidate in (base, artifact_parent):
            if any(
                candidate.is_relative_to(root.resolve()) for root in reference_roots
            ):
                raise HarnessError("Artifact destination is inside a reference tree")
        if artifact_parent.is_relative_to(workspace):
            raise HarnessError("Artifact destination is inside the working workspace")
    context = f"Case: {case_id}/{check_name}\nReference: {expected.resolve()}\nWorkspace: {workspace}\n"
    context += reference_details
    workspace.mkdir(parents=True, exist_ok=True)
    try:
        yield
    except Exception as error:
        summary = context + str(error)
        if artifact_parent is not None:
            destination = artifact_parent
            try:
                artifact_parent.mkdir(parents=True, exist_ok=True)
                destination = Path(tempfile.mkdtemp(prefix="run-", dir=artifact_parent))
                output = destination / "workspace"
                for source in workspace.rglob("*"):
                    # Never dereference rejected output symlinks while retaining diagnostics.
                    if source.is_symlink() or not source.is_file():
                        continue
                    target = output / source.relative_to(workspace)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, target)
                (destination / "failure.txt").write_text(summary, encoding="utf-8")
            except OSError as retention_error:
                summary += (
                    f"\nArtifact retention failed ({destination}): {retention_error}"
                )
            else:
                summary += f"\nArtifacts: {destination}"
        raise HarnessError(summary) from error


BRANCHES = ("v2.9", "v2.11", "v2.12", "v2.13", "v3.0")
NUMPY_FORMATS = ("numpy-array-wrap-with-annotated", "numpy-array-use-type-var")


@dataclass(frozen=True)
class DemoCase:
    repo: Path
    python_version: tuple[int, int]
    branch: str
    numpy_format: str

    @property
    def id(self) -> str:
        major, minor = self.python_version
        return f"python-{major}.{minor}-pybind11-{self.branch}-{self.numpy_format}"

    @property
    def stubs_root(self) -> Path:
        return self.repo / "tests/stubs"

    @property
    def errors_root(self) -> Path:
        return self.repo / "tests/errors"

    @property
    def catalog_path(self) -> Path:
        return self.repo / "tests/snapshot_cases.toml"


def make_case(
    repo: Path,
    python_version: tuple[int, int],
    branch: str | None,
    numpy_format: str | None,
) -> DemoCase:
    if python_version < (3, 10):
        raise HarnessError("The test harness requires Python >=3.10")
    if branch not in BRANCHES or numpy_format not in NUMPY_FORMATS:
        raise HarnessError(
            "Native tests require --pybind11-branch and --numpy-format; use tox to build the matching demo"
        )
    case = DemoCase(repo.resolve(), python_version, branch, numpy_format)
    from snapshot_catalog import load_catalog

    try:
        catalog = load_catalog(case.repo)
        for kind in ("stubs", "errors"):
            catalog.mapping(case.id, kind)
    except HarnessError as error:
        raise HarnessError(f"Case {case.id}: {error}") from error
    return case
