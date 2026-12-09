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
Tox installs the build and test dependencies into each matrix environment,
builds the demo, and runs all tests, including the snapshot helper tests:

```sh
uv python install 3.10 3.11 3.12 3.13 3.14 3.15
uv tool install tox --with tox-uv
tox -e py313-pb30-naa                 # annotated NumPy arrays
tox -e py313-pb30-nutv                # type-var NumPy arrays
tox -e py314-pb30-naa,py315-pb30-naa  # Python 3.14 and 3.15
tox                                 # full compatibility matrix
```

Tox builds the demo without additional pip build isolation: build dependencies
and the selected pybind11 series live at stable paths within each tox environment.
Tox owns the demo's native build dependencies and matrix versions. The demo is
an internal test fixture: standalone isolated pip builds are not supported.
Its `pyproject.toml` declares only the build backend requirement.
Native build state is retained in `.tox/<environment>/native-build`, so unchanged
sources are not recompiled. CMake automatically uses ccache if available; an
explicit `CMAKE_CXX_COMPILER_LAUNCHER` takes precedence. `CCACHE_*` settings are
forwarded through tox. Native builds default to two jobs; override with
`CMAKE_BUILD_PARALLEL_LEVEL`. Recreate an environment with `tox -r` for a clean build.

Tox packages the generator as a shared wheel. CI uses the same tox environments
with `--installpkg dist/<wheel>` to test the release artifact instead.
Checks generate output in pytest temporary directories and compare the filenames
and bytes. They never modify or stage references. Failures show the case,
reference path, and content diff. CI retains generated output on failure.

To rerun checks in an already prepared environment without rebuilding:

```sh
.tox/py313-pb30-naa/bin/python -I -m pytest \
  --numpy-format numpy-array-wrap-with-annotated
```

This uses the installed generator and demo; rerun tox after changing their source.
The snapshot series is derived from the installed pybind11 version, which tox also
uses to build the demo.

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
