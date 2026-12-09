import subprocess
import sys
from types import SimpleNamespace

import pytest
import snapshot_helpers as snapshots
import test_demo_errors as errors_test
import test_demo_stubs as stubs_test


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    stubs = root / "tests/stubs"
    stubs.mkdir(parents=True)
    (stubs / "shared.pyi").write_bytes(b"old\n")
    (root / "tests/snapshot_cases.toml").write_text(
        '[cases.a.stubs]\n"demo/__init__.pyi" = "shared.pyi"\n'
        '[cases.b.stubs]\n"demo/__init__.pyi" = "shared.pyi"\n'
    )
    return root


def test_comparison_and_diff_are_read_only(repo):
    before = snapshots.read_tree(repo)
    snapshots.check_snapshot(repo, "a", "stubs", {"demo/__init__.pyi": b"old\n"})
    with pytest.raises(AssertionError, match="Changed: demo/__init__.pyi") as error:
        snapshots.check_snapshot(repo, "a", "stubs", {"demo/__init__.pyi": b"new\n"})
    assert "-old\n+new\n" in str(error.value)
    assert "shared.pyi" in str(error.value)
    assert snapshots.read_tree(repo) == before


@pytest.mark.parametrize("update", [False, True])
def test_file_set_changes_require_manual_mapping_edits(repo, update):
    before = snapshots.read_tree(repo)
    with pytest.raises(
        AssertionError, match="Missing:.*demo/__init__.pyi.*Unexpected:.*extra.pyi"
    ):
        snapshots.check_snapshot(
            repo, "a", "stubs", {"extra.pyi": b"new\n"}, update=update
        )
    assert snapshots.read_tree(repo) == before


def test_updates_use_stable_shared_paths_without_editing_manifest(repo):
    before = snapshots.read_tree(repo)
    actual = {"demo/__init__.pyi": b"new\n"}
    snapshots.check_snapshot(repo, "a", "stubs", actual, update=True)
    after = snapshots.read_tree(repo)
    assert after == {**before, "tests/stubs/shared.pyi": b"new\n"}
    snapshots.check_snapshot(repo, "b", "stubs", actual)
    snapshots.check_snapshot(repo, "a", "stubs", actual, update=True)
    assert snapshots.read_tree(repo) == after


def test_unknown_case_and_missing_reference_are_errors(repo):
    with pytest.raises(AssertionError, match="Unknown snapshot case"):
        snapshots.check_snapshot(repo, "unknown", "stubs", {}, update=True)
    (repo / "tests/stubs/shared.pyi").unlink()
    with pytest.raises(FileNotFoundError):
        snapshots.check_snapshot(
            repo, "a", "stubs", {"demo/__init__.pyi": b"new"}, update=True
        )
    assert not (repo / "tests/stubs/shared.pyi").exists()


def test_command_failure_reports_exact_status_and_output(tmp_path):
    with pytest.raises(AssertionError, match="exit 2, expected 1") as error:
        snapshots.run_command(
            [sys.executable, "-c", "import sys; print('details'); sys.exit(2)"],
            cwd=tmp_path,
            expected_status=1,
        )
    assert "details" in str(error.value)


@pytest.mark.parametrize("failure", ["exit", "empty", "format", "normalized-empty"])
def test_failed_stub_generation_cannot_update_references(
    repo, tmp_path, monkeypatch, failure
):
    before = snapshots.read_tree(repo)
    monkeypatch.setattr(stubs_test, "REPO", repo)

    def generate(argv, **kwargs):
        if failure != "empty":
            output = tmp_path / "output/demo/__init__.pyi"
            output.parent.mkdir(parents=True)
            output.write_bytes(b"new\n")
        return subprocess.CompletedProcess(
            argv, 2 if failure == "exit" else 0, b"", b"failed"
        )

    def format_output(output, repo):
        if failure == "format":
            raise AssertionError("Formatter failed")
        if failure == "normalized-empty":
            (output / "demo/__init__.pyi").unlink()

    monkeypatch.setattr(snapshots.subprocess, "run", generate)
    monkeypatch.setattr(snapshots, "format_stubs", format_output)
    config = SimpleNamespace(
        getoption=lambda name: (
            True if name == "update_snapshots" else snapshots.NUMPY_FORMATS[0]
        )
    )
    with pytest.raises(AssertionError):
        stubs_test.test_demo_stubs("a", tmp_path, config)
    assert snapshots.read_tree(repo) == before


@pytest.mark.parametrize("failure", ["status", "traceback", "marker", "output"])
def test_invalid_error_run_cannot_update_references(
    repo, tmp_path, monkeypatch, failure
):
    before = snapshots.read_tree(repo)
    monkeypatch.setattr(errors_test, "REPO", repo)
    stderr = b"Terminating due to previous errors"
    if failure == "traceback":
        stderr += b"\nTraceback (most recent call last)"
    if failure == "marker":
        stderr = b"some other failure"
    if failure == "output":
        (tmp_path / "output").mkdir()
        (tmp_path / "output/unexpected.pyi").touch()
    monkeypatch.setattr(
        snapshots.subprocess,
        "run",
        lambda argv, **kwargs: subprocess.CompletedProcess(
            argv, 0 if failure == "status" else 1, b"", stderr
        ),
    )
    config = SimpleNamespace(getoption=lambda name: True)
    with pytest.raises(AssertionError):
        errors_test.test_demo_errors("a", tmp_path, config)
    assert snapshots.read_tree(repo) == before


def test_error_normalization_preserves_diagnostics_and_order(tmp_path, monkeypatch):
    stderr = b"second 0xDEADBEEF\nfirst 0x123\nTerminating due to previous errors\n"
    monkeypatch.setattr(
        snapshots.subprocess,
        "run",
        lambda argv, **kwargs: subprocess.CompletedProcess(argv, 1, b"", stderr),
    )
    assert snapshots.generate_errors(tmp_path) == {
        "demo.errors.stderr.txt": b"second 0x1234abcd5678\nfirst 0x1234abcd5678\nTerminating due to previous errors\n"
    }
