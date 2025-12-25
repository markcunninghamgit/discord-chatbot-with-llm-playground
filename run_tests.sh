#!/usr/bin/env bash
set -euo pipefail

# Timeout for the test run (seconds). Can be overridden by exporting TIMEOUT_SECONDS.
TIMEOUT_SECONDS="${TIMEOUT_SECONDS:-300}"

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

if [ -f deps/requirements.txt ]; then
  pip install -r deps/requirements.txt
fi

if [ -f deps/dev-requirements.txt ]; then
  pip install -r deps/dev-requirements.txt
fi

# Use coreutils `timeout` if available to ensure test runs cannot hang indefinitely.
# Run pytest with very verbose, unbuffered output and local tracebacks to aid debugging
# when tests hang or are slow. Use `-s` to show prints from tests.
PYTEST_OPTS=("-vv" "-s" "--showlocals" "--durations=10")
if command -v timeout >/dev/null 2>&1; then
  timeout "${TIMEOUT_SECONDS}s" pytest "${PYTEST_OPTS[@]}"
else
  pytest "${PYTEST_OPTS[@]}"
fi
