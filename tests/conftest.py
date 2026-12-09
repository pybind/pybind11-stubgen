import sys
from importlib.metadata import PackageNotFoundError, version

import pytest
from snapshot_helpers import NUMPY_FORMATS


def pytest_addoption(parser):
    group = parser.getgroup("demo snapshots")
    group.addoption("--numpy-format", choices=NUMPY_FORMATS)
    group.addoption("--update-snapshots", action="store_true", default=False)


@pytest.fixture
def demo_case(pytestconfig):
    numpy_format = pytestconfig.getoption("numpy_format")
    if not numpy_format:
        raise pytest.UsageError(
            "Native tests require --numpy-format; "
            "use tox to build and install the matching demo."
        )
    try:
        pybind11_version = version("pybind11")
    except PackageNotFoundError as exc:
        raise pytest.UsageError(
            "Native tests require pybind11; use tox to prepare the environment."
        ) from exc
    branch = "v" + ".".join(pybind11_version.split(".")[:2])
    return (
        f"python-{sys.version_info.major}.{sys.version_info.minor}"
        f"-pybind11-{branch}-{numpy_format}"
    )
