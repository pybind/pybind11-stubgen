from snapshot_helpers import REPO, check_snapshot, generate_errors


def test_demo_errors(demo_case, tmp_path, pytestconfig):
    actual = generate_errors(tmp_path)
    check_snapshot(
        REPO,
        demo_case,
        "errors",
        actual,
        update=pytestconfig.getoption("update_snapshots"),
    )
