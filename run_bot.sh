#!/usr/bin/env bash
set -euo pipefail

# Activate local venv if present
if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

# If no args were provided, prefer config/secrets located in `src/` when present.
if [ "$#" -eq 0 ]; then
  ARGS=()
  if [ -f "src/config.json" ]; then
    ARGS+=("--config" "src/config.json")
  fi
  if [ -f "src/secrets.json" ]; then
    ARGS+=("--secrets" "src/secrets.json")
  fi
  python -m src.cli "${ARGS[@]}"
else
  python -m src.cli "$@"
fi
