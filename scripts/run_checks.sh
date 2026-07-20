#!/usr/bin/env bash
# Run the same checks CI runs: lint, type-check, tests with coverage.
# Usage: ./scripts/run_checks.sh

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

echo "== ruff =="
ruff check .

echo "== mypy =="
mypy src/aetherserve

echo "== pytest =="
pytest --cov --cov-report=term-missing

echo "All checks passed."
