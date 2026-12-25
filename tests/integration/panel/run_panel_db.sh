#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
TEST_DIR="$ROOT/tests/integration/panel"

DB="hotspotforge_panel_test"
PG_CONTAINER=""

cleanup() {
    if [ -n "$PG_CONTAINER" ]; then
        docker rm -f "$PG_CONTAINER" >/dev/null 2>&1 || true
    fi
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "=== HotspotForge Panel Database Integration ==="

PG_CONTAINER=$(docker run -d --rm \
    --network none \
    -e POSTGRES_PASSWORD=hf-disposable-admin-test-only \
    -e POSTGRES_DB="$DB" \
    postgres:14)

ready=0

for i in $(seq 1 40); do
    if docker exec "$PG_CONTAINER" \
        pg_isready -h 127.0.0.1 \
        -U postgres -d "$DB" >/dev/null 2>&1; then
        ready=1
        break
    fi
    sleep 1
done

if [ "$ready" -ne 1 ]; then
    echo "FAIL: PostgreSQL startup"
    exit 1
fi

run_sql_file() {
    docker exec -i "$PG_CONTAINER" \
        psql -X -q -v ON_ERROR_STOP=1 \
        -U postgres -d "$DB" < "$1"
}

echo "Installing database roles..."
run_sql_file "$ROOT/database/bootstrap_roles.sql"

echo "Installing database schema..."
run_sql_file "$ROOT/database/schema.sql"

echo "Applying service permissions..."
run_sql_file "$ROOT/database/permissions.sql"

echo "Creating restricted panel user..."
run_sql_file "$TEST_DIR/bootstrap_test_user.sql"

run_sql_file "$TEST_DIR/test_plans.sql"

echo "Testing real PHP PostgreSQL connection..."

docker run --rm \
    --network "container:$PG_CONTAINER" \
    -v "$TEST_DIR:/hf-test:ro" \
    hotspotforge-panel:test \
    php /hf-test/test_connection.php

echo "Testing real voucher issuance..."

docker run --rm \
    --network "container:$PG_CONTAINER" \
    -v "$TEST_DIR:/hf-test:ro" \
    hotspotforge-panel:test \
    php /hf-test/test_issuance.php

echo "PASS: Panel database integration"
