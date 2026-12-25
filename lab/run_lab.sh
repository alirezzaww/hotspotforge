#!/usr/bin/env bash
set -euo pipefail
if [[ "${1:-}" != '--i-understand-local-lab' ]]; then
  echo 'Usage: bash lab/run_lab.sh --i-understand-local-lab' >&2
  exit 2
fi
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [[ "$(docker context show)" != 'desktop-linux' ]]; then
  echo 'BLOCKED: Docker context must be desktop-linux' >&2
  exit 2
fi
if [[ -n "${DOCKER_HOST:-}" ]]; then
  echo 'BLOCKED: DOCKER_HOST must be unset' >&2
  exit 2
fi
if [[ -n "${COMPOSE_PROJECT_NAME:-}" ]]; then
  echo 'BLOCKED: COMPOSE_PROJECT_NAME must be unset' >&2
  exit 2
fi
if [[ -n "${DOCKER_CONTEXT:-}" ]]; then
  echo 'BLOCKED: DOCKER_CONTEXT must be unset; use docker context use desktop-linux' >&2
  exit 2
fi
python3 -m checks.prepare_lab_schema
COMPOSE=(docker compose -f lab/compose.yaml -p hotspotforge-v04-lab)
"${COMPOSE[@]}" up -d --wait
DB=("${COMPOSE[@]}" exec -T postgres psql -X -v ON_ERROR_STOP=1 -U hf_lab_admin -d hf_schema_test)
"${DB[@]}" < lab/bootstrap_roles.sql
# A successful first installation is not idempotent. A second run fails safely.
"${COMPOSE[@]}" exec -T postgres psql -X -1 -v ON_ERROR_STOP=1 -U hf_lab_admin -d hf_schema_test < lab/generated/schema-lab.sql
"${DB[@]}" < lab/verify.sql
printf '\nLab verification passed. Do NOT use this bootstrap in production.\n'
