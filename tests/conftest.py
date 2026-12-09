import sys

import pytest
from snapshot_helpers import NUMPY_FORMATS


def pytest_addoption(parser):
    group = parser.getgroup("demo snapshots")
    group.addoption("--pybind11-branch", help="Reference series, e.g. v3.0")
    group.addoption("--numpy-format", choices=NUMPY_FORMATS)
    group.addoption("--update-snapshots", action="store_true", default=False)


@pytest.fixture
def demo_case(pytestconfig):
    branch = pytestconfig.getoption("pybind11_branch")
    numpy_format = pytestconfig.getoption("numpy_format")
    if not branch or not numpy_format:
        raise pytest.UsageError(
            "Native tests require --pybind11-branch and --numpy-format; "
            "use tox to build and install the matching demo."
        )
    return (
        f"python-{sys.version_info.major}.{sys.version_info.minor}"
        f"-pybind11-{branch}-{numpy_format}"
    )
