# Testing

The native demo models a C++ library (`demo-lib`), its bindings
(`py-demo/bindings`), and a mixed Python/native package (`py-demo`).
Scikit-build-core builds the library and bindings together into the demo wheel.

## Run checks

The snapshot helper tests need no compiler or native dependencies:

```sh
uv run --no-project --with 'pytest>=8,<9' \
  --with 'tomli>=2,<3; python_version < "3.11"' python -m pytest tests/test_snapshot_helpers.py
```

Native tests require a C++ compiler, uv, and the matrix's Python interpreters.
Tox installs the dependencies, builds the demo using `install-demo-module.sh`,
and runs all tests, including the snapshot helper tests:

```sh
uv python install 3.10 3.11 3.12 3.13
uv tool install tox --with tox-uv
tox -e py313-pb30-naa                 # annotated NumPy arrays
tox -e py313-pb30-nutv                # type-var NumPy arrays
tox                                 # full compatibility matrix
```

The installer fetches the selected pybind11 release series from PyPI (for example,
`--pybind11-branch v3.0` selects `pybind11==3.0.*`). Builds are isolated, with
build dependencies declared in `py-demo/pyproject.toml`. The installer uses pip
25.3 or newer to constrain pybind11 only within the build environment.
Builds use temporary directories, without cloning or separately installing C++ libraries.
Checks generate output in pytest temporary directories and compare the filenames
and bytes. They never modify or stage references. Failures show the case,
reference path, and content diff. CI retains generated output on failure.

To rerun checks in an already prepared environment without rebuilding:

```sh
.tox/py313-pb30-naa/bin/python -I -m pytest \
  --pybind11-branch v3.0 --numpy-format numpy-array-wrap-with-annotated
```

This uses the installed generator and demo; rerun tox after changing their source.

## Shared snapshots

`snapshot_cases.toml` maps each case's logical output filenames to reference files
under `stubs/` or `errors/`. Many cases deliberately reference the same file.
Payload names such as `shared.pyi` and `py310-pb213-annotated.pyi` are stable names,
not version-selection rules. The manifest alone selects the expected content.
Unknown cases and missing references are errors.

## Update references

Update a representative case explicitly, then check the matrix **without** updates:

```sh
tox -e py313-pb30-naa -- --update-snapshots
git diff -- tests/stubs tests/errors tests/snapshot_cases.toml
tox
```

Use `-k demo_stubs` or `-k demo_errors` after `--` to select just one check.
Generation, formatting, expected exit statuses, and output-file checks must pass
before references can be updated.

Updates overwrite changed mapped files **in place**. Updating a shared file
intentionally changes every case using it; the manifest and filenames stay put.
Do not bulk-update disagreeing cases: later writes would overwrite earlier ones.
Instead, when a real compatibility difference requires a new variant:

1. Copy the existing reference to a descriptive, stable filename.
2. Point only the affected cases at the new file in the manifest.
3. Update those cases and rerun the full matrix without updates.

Adding or removing logical output files also requires an explicit manifest edit.
For additions, create the mapped reference file (an empty file is sufficient),
then update. For removals, delete the mapping and remove the reference only when
no other case uses it. An update cannot silently accept missing or extra output.

Updates are ordinary file writes, not transactions. Review the Git diff even if
a later test fails. Nothing is automatically staged, renamed, deduplicated, or
cleaned up.

To add a native regression, adjust the demo fixture, inspect a failing check,
update the intended references, and verify the affected cases and full matrix.
