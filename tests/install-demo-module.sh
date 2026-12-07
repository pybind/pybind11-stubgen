#!/bin/bash

set -euo pipefail

PYBIND11_BRANCH="${PYBIND11_BRANCH:-}"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --pybind11-branch)
      PYBIND11_BRANCH="${2:?Missing pybind11 series}"
      shift 2
      ;;
    *) echo "Unknown argument: $1" >&2; exit 1 ;;
  esac
done
: "${PYBIND11_BRANCH:?Specify --pybind11-branch (e.g. v3.0)}"

TESTS_ROOT="$(cd "$(dirname "$0")" && pwd)"
# Constrain only the isolated build; dependencies are declared in pyproject.toml.
BUILD_CONSTRAINT="$(mktemp)"
trap 'rm -f "$BUILD_CONSTRAINT"' EXIT
printf 'pybind11==%s.*\n' "${PYBIND11_BRANCH#v}" > "$BUILD_CONSTRAINT"
python -m pip install --build-constraint "$BUILD_CONSTRAINT" \
  --no-deps --force-reinstall "${TESTS_ROOT}/py-demo"
