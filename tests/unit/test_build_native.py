import json
import os
import sys
from pathlib import Path

import pytest

from build_native import (
    build_command,
    expected_versions,
    install_command,
    new_run_dir,
    run_logged,
)

PINS = {
    "pybind11": "2.9.2",
    "cmake": "3.31.10",
    "ninja": "1.13.2",
}


def test_explicit_versions_are_required():
    env = {
        "STUBGEN_" + k.upper().replace("-", "_") + "_VERSION": v
        for k, v in PINS.items()
    }
    assert expected_versions(env) == PINS
    del env["STUBGEN_CMAKE_VERSION"]
    with pytest.raises(RuntimeError, match="STUBGEN_CMAKE_VERSION"):
        expected_versions(env)


def test_run_directories_are_owned_unique_and_not_source(tmp_path):
    repo = tmp_path / "repo"
    prefix = tmp_path / "env"
    first = new_run_dir(prefix, repo)
    second = new_run_dir(prefix, repo)
    other = new_run_dir(tmp_path / "env-other", repo)
    assert first != second != other
    assert first.is_relative_to(prefix / "tmp/native")
    assert other.is_relative_to(tmp_path / "env-other/tmp/native")
    with pytest.raises(RuntimeError):
        new_run_dir(repo, repo)
    with pytest.raises(RuntimeError):
        new_run_dir(repo / "tests/py-demo", repo)
    linked = tmp_path / "linked-env"
    linked.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (linked / "tmp").symlink_to(outside, target_is_directory=True)
    with pytest.raises(RuntimeError):
        new_run_dir(linked, repo)
    assert list(outside.iterdir()) == []


def test_commands_target_interpreter_tools_and_wheel_without_dependency_resolution(
    tmp_path,
):
    source, run = tmp_path / "fixture", tmp_path / "run"
    pb, eigen = tmp_path / "pb", tmp_path / "eigen"
    command = build_command("/env/bin/python", source, run, PINS, pb, eigen)
    assert command[:8] == [
        "uv",
        "build",
        "--wheel",
        "--no-build-isolation",
        "--no-cache",
        "--python",
        "/env/bin/python",
        "--out-dir",
    ]
    assert f"cmake.define.pybind11_DIR={pb}" in command
    assert f"cmake.define.Eigen3_DIR={eigen}" in command
    assert "cmake.define.STUBGEN_PYBIND11_VERSION=2.9.2" in command
    assert "cmake.version===3.31.10" in command
    assert "ninja.version===1.13.2" in command
    assert f"build-dir={run / 'cmake'}" in command
    assert command[-1] == str(source)
    wheel = run / "wheel/demo.whl"
    assert install_command("/env/bin/python", wheel) == [
        "uv",
        "pip",
        "install",
        "--python",
        "/env/bin/python",
        "--no-deps",
        "--reinstall-package",
        "py-demo",
        "--no-cache",
        str(wheel),
    ]


@pytest.mark.parametrize("status", [0, 7])
def test_real_process_status_and_output_are_retained(tmp_path, status):
    command = [
        sys.executable,
        "-c",
        f"print('process-output'); raise SystemExit({status})",
    ]
    log = tmp_path / "process.log"
    if status:
        with pytest.raises(RuntimeError, match="exit 7"):
            run_logged(command, cwd=tmp_path, log=log, env=dict(os.environ))
    else:
        run_logged(command, cwd=tmp_path, log=log, env=dict(os.environ))
    lines = log.read_text().splitlines()
    assert json.loads(lines[0]) == command
    assert lines[-1] == "process-output"


def test_failed_process_diagnostics_survive_log_reread_error(tmp_path, monkeypatch):
    command = [sys.executable, "-c", "print('process-output'); raise SystemExit(7)"]
    log = tmp_path / "process.log"
    read_text = Path.read_text

    def fail_log_read(path, *args, **kwargs):
        if path == log:
            raise OSError("injected log reread failure")
        return read_text(path, *args, **kwargs)

    with monkeypatch.context() as scoped:
        scoped.setattr(Path, "read_text", fail_log_read)
        with pytest.raises(RuntimeError, match="exit 7") as caught:
            run_logged(command, cwd=tmp_path, log=log, env=dict(os.environ))
    message = str(caught.value)
    assert repr(command) in message
    assert str(log) in message
    lines = log.read_text().splitlines()
    assert json.loads(lines[0]) == command
    assert lines[-1] == "process-output"


def test_timeout_and_log_creation_failure_are_errors(tmp_path):
    with pytest.raises(RuntimeError, match="timed out"):
        run_logged(
            [sys.executable, "-c", "import time; time.sleep(2)"],
            cwd=tmp_path,
            log=tmp_path / "timeout.log",
            env=dict(os.environ),
            timeout=0.05,
        )
    assert (tmp_path / "timeout.log").is_file()
    blocked = tmp_path / "blocked.log"
    blocked.mkdir()
    sentinel = tmp_path / "ran"
    with pytest.raises(OSError):
        run_logged(
            [
                sys.executable,
                "-c",
                f"from pathlib import Path; Path({str(sentinel)!r}).touch()",
            ],
            cwd=tmp_path,
            log=blocked,
            env=dict(os.environ),
        )
    assert not sentinel.exists()


@pytest.mark.parametrize("wheel_count", [0, 1, 2])
def test_main_builds_and_installs_one_wheel(tmp_path, monkeypatch, wheel_count):
    import build_native

    run = tmp_path / "run"
    run.mkdir()
    monkeypatch.setattr(build_native, "new_run_dir", lambda *args: run)
    for name, version in PINS.items():
        monkeypatch.setenv("STUBGEN_" + name.upper() + "_VERSION", version)
    for key in (
        "SKBUILD_BUILD_DIR",
        "CMAKE_ARGS",
        "CMAKE_PREFIX_PATH",
        "CMAKE_TOOLCHAIN_FILE",
    ):
        monkeypatch.setenv(key, "unwanted")

    class Distribution:
        def locate_file(self, path):
            directory = tmp_path / path
            directory.mkdir(parents=True, exist_ok=True)
            for config in ("pybind11Config.cmake", "Eigen3Config.cmake"):
                (directory / config).touch()
            return directory

    monkeypatch.setattr(
        build_native.importlib.metadata, "distribution", lambda name: Distribution()
    )
    calls = []

    def run_command(command, *, cwd, log, env):
        calls.append(command)
        assert not any(key.startswith("SKBUILD_") for key in env)
        assert "CMAKE_ARGS" not in env
        assert "CMAKE_PREFIX_PATH" not in env
        assert "CMAKE_TOOLCHAIN_FILE" not in env
        assert env["CMAKE_BUILD_PARALLEL_LEVEL"] == "2"
        if len(calls) == 1:
            (run / "wheel").mkdir()
            for index in range(wheel_count):
                (run / "wheel" / f"demo-{index}.whl").touch()

    monkeypatch.setattr(build_native, "run_logged", run_command)
    assert build_native.main() == (0 if wheel_count == 1 else 1)
    assert len(calls) == (2 if wheel_count == 1 else 1)
    if wheel_count == 1:
        assert calls[1] == install_command(sys.executable, run / "wheel/demo-0.whl")
    assert not (run / "evidence.json").exists()
