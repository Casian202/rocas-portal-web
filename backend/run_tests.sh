#!/usr/bin/env bash
# run_tests.sh — Run pytest inside the backend Docker container.
#
# Usage (from host via run-tests.ps1):
#   docker compose exec backend bash /app/run_tests.sh [extra pytest args]
#
# Usage (directly inside the container):
#   bash /app/run_tests.sh -k test_create_ticket
#
set -euo pipefail

# ── Create test database if it doesn't exist ───────────────────────────────────
echo "==> Ensuring test database 'itsm_test_db' exists..."
# Use the real POSTGRES_PASSWORD from the environment (set in the backend
# container) instead of a hardcoded literal, falling back to the historical
# default for local/dev setups.
PGPASSWORD="${POSTGRES_PASSWORD:-itsm_password}" psql \
  -h postgres \
  -U "${POSTGRES_USER:-itsm_user}" \
  -d postgres \
  -c "CREATE DATABASE itsm_test_db;" \
  2>/dev/null || echo "    (database already exists, continuing)"

# ── Run pytest ─────────────────────────────────────────────────────────────────
echo ""
echo "==> Running pytest..."
cd /app

pytest tests/ \
  -v \
  --tb=short \
  --cov=services \
  --cov-report=term-missing \
  --cov-report=html:/app/htmlcov \
  "$@"
