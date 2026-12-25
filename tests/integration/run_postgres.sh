#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
IMAGE="postgres:14"
CONTAINER="hotspotforge-pg-$$"
DB="hotspotforge_test"

cleanup() {
    docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "Starting isolated PostgreSQL 14..."
docker run -d --rm \
    --name "$CONTAINER" \
    --network none \
    -e POSTGRES_PASSWORD=hotspotforge_test_only \
    -e POSTGRES_DB="$DB" \
    "$IMAGE" >/dev/null

echo "Waiting for PostgreSQL..."
ready=0
for i in $(seq 1 40); do
    if docker exec "$CONTAINER" \
        pg_isready -U postgres -d "$DB" >/dev/null 2>&1; then
        ready=1
        break
    fi
    sleep 1
done

if [ "$ready" -ne 1 ]; then
    echo "ERROR: PostgreSQL did not become ready" >&2
    exit 1
fi

echo "Bootstrapping roles..."
docker exec -i "$CONTAINER" \
    psql -X -v ON_ERROR_STOP=1 \
    -U postgres -d "$DB" \
    < "$ROOT/database/bootstrap_roles.sql"

echo "Installing schema..."
docker exec -i "$CONTAINER" \
    psql -X -v ON_ERROR_STOP=1 \
    -U postgres -d "$DB" \
    < "$ROOT/database/schema.sql"

echo "Applying service permissions..."

docker exec -i "$CONTAINER" \
    psql -X -v ON_ERROR_STOP=1 \
    -U postgres -d "$DB" \
    < "$ROOT/database/permissions.sql"

echo "Testing database permissions..."

docker exec -i "$CONTAINER" \
    psql -X -v ON_ERROR_STOP=1 \
    -U postgres -d "$DB" \
    < "$ROOT/tests/integration/test_database_permissions.sql"

echo "Running voucher recovery integration test..."
docker exec -i "$CONTAINER" \
    psql -X -v ON_ERROR_STOP=1 \
    -U postgres -d "$DB" \
    < "$ROOT/tests/integration/test_voucher_recovery.sql"

echo "Running voucher concurrency integration test..."

python3 "$ROOT/tests/integration/test_voucher_concurrency.py" \
    "$CONTAINER" "$DB"

echo "PASS: PostgreSQL integration suite"
