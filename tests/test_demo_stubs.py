from snapshot_helpers import REPO, check_snapshot, generate_stubs


def test_demo_stubs(demo_case, tmp_path, pytestconfig):
    actual = generate_stubs(tmp_path, pytestconfig.getoption("numpy_format"))
    check_snapshot(
        REPO,
        demo_case,
        "stubs",
        actual,
        update=pytestconfig.getoption("update_snapshots"),
    )
