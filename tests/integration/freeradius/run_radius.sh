#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
TEST_DIR="$ROOT/tests/integration/freeradius"

PG_IMAGE="postgres:14"
RADIUS_IMAGE="hotspotforge-freeradius:test"
DB="hotspotforge_radius_test"

PG_CONTAINER=""

cleanup() {
    if [ -n "$PG_CONTAINER" ]; then
        docker rm -f "$PG_CONTAINER" >/dev/null 2>&1 || true
    fi
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "=== HotspotForge RADIUS integration ==="

echo "Starting isolated PostgreSQL..."

PG_CONTAINER=$(docker run -d --rm \
    --network none \
    -e POSTGRES_PASSWORD=hf-disposable-admin-test-only \
    -e POSTGRES_DB="$DB" \
    "$PG_IMAGE")

echo "Waiting for PostgreSQL..."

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
    echo "ERROR: PostgreSQL startup failed"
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

echo "Creating restricted RADIUS login..."
run_sql_file "$TEST_DIR/bootstrap_test_user.sql"

echo "Testing PostgreSQL connection from RADIUS image..."

docker run --rm \
    --network "container:$PG_CONTAINER" \
    -e PGPASSWORD=hf-radius-disposable-test-only \
    "$RADIUS_IMAGE" \
    psql -X -v ON_ERROR_STOP=1 \
    -h 127.0.0.1 \
    -U hf_radius_test \
    -d "$DB" \
    -P pager=off \
    -c "SELECT current_user, current_database();" \
    -c "SELECT count(*) FROM cafe_radius.radcheck;" \
    -c "SELECT count(*) FROM cafe_radius.radreply;" \
    -c "SELECT count(*) FROM cafe_radius.radusergroup;" \
    -c "SELECT count(*) FROM cafe_accounting.radacct;"

echo "PASS: Restricted PostgreSQL connection"
echo "PASS: RADIUS authentication views accessible"
echo "PASS: Accounting table accessible"
echo "PASS: RADIUS database integration stage 1"

echo "Generating HotspotForge RADIUS configurations..."

python3 "$ROOT/checks/render_radius.py" \
    --listen-ip 127.0.0.1 \
    --accounting-listen-ip 127.0.0.1 \
    --nas-ip 192.0.2.6 \
    --packet-source-ip 127.0.0.1 \
    --recovery-client-ip 192.0.2.6

echo "Validating FreeRADIUS PostgreSQL configuration..."

docker run --rm \
    --network "container:$PG_CONTAINER" \
    -v "$TEST_DIR:/hf-test:ro" \
    -v "$ROOT/lab/generated/radius:/hf-generated:ro" \
    "$RADIUS_IMAGE" \
    sh -ec '
        sh /hf-test/configure_radius.sh

        if freeradius -XC > /tmp/radius-check.log 2>&1; then
            tail -n 8 /tmp/radius-check.log
        else
            echo "ERROR: FreeRADIUS configuration failed"
            tail -n 45 /tmp/radius-check.log |
                sed -E "/password|secret/Id"
            exit 1
        fi
    '

echo "PASS: FreeRADIUS SQL configuration validation"
echo "PASS: RADIUS integration stage 2"

echo "Creating test voucher..."

run_sql_file "$TEST_DIR/test_voucher.sql"
run_sql_file "$TEST_DIR/test_security.sql"

echo "Running real RADIUS authentication..."

docker run --rm \
    --network "container:$PG_CONTAINER" \
    -v "$TEST_DIR:/hf-test:ro" \
    -v "$ROOT/lab/generated/radius:/hf-generated:ro" \
    "$RADIUS_IMAGE" \
    sh -ec '
        sh /hf-test/configure_radius.sh
        sh /hf-test/test_auth.sh
    '

echo "Verifying database reservation..."

RESULT=$(docker exec "$PG_CONTAINER" \
    psql -X -At -v ON_ERROR_STOP=1 \
    -U postgres -d "$DB" \
    -c "
        SELECT count(*)
        FROM cafe_radius.quota_grants
        WHERE username = 'CF97000001'
          AND granted_bytes = 500000000
          AND closed_at IS NOT NULL;
    ")

if [ "$RESULT" != "1" ]; then
    echo "FAIL: Expected exactly one closed reservation"
    exit 1
fi

echo "PASS: Database reservation verified"
echo "PASS: RADIUS integration stage 3"

echo "Verifying security-related database state..."

RESULT=$(docker exec "$PG_CONTAINER" \
    psql -X -At -v ON_ERROR_STOP=1 \
    -U postgres -d "$DB" \
    -c "
        SELECT CASE WHEN
            count(*) = 2
            AND count(DISTINCT username) = 2
            AND count(*) FILTER (
                WHERE granted_bytes = 500000000
            ) = 2
        THEN 'PASS' ELSE 'FAIL' END
        FROM cafe_radius.quota_grants
        WHERE username IN ('CF97000001', 'CF97000002');
    ")

if [ "$RESULT" != "PASS" ]; then
    echo "FAIL: Unexpected quota reservations"
    exit 1
fi

echo "PASS: No duplicate quota reservations"
echo "PASS: RADIUS integration stage 4"

echo "Verifying accounting database state..."

run_sql_file "$TEST_DIR/verify_accounting.sql"

echo "PASS: RADIUS integration stage 5"

echo "Running voucher reconnection test..."

docker run --rm \
    --network "container:$PG_CONTAINER" \
    -v "$TEST_DIR:/hf-test:ro" \
    -v "$ROOT/lab/generated/radius:/hf-generated:ro" \
    "$RADIUS_IMAGE" \
    sh -ec '
        sh /hf-test/configure_radius.sh

        LOG=/tmp/hf-reconnect-runtime.log
        : > "$LOG"

        freeradius -X > "$LOG" 2>&1 &
        PID=$!

        trap "kill $PID 2>/dev/null || true" EXIT

        ready=0

        for i in $(seq 1 30); do
            if grep -q "Ready to process requests" "$LOG"; then
                ready=1
                break
            fi

            if ! kill -0 "$PID" 2>/dev/null; then
                break
            fi

            sleep 1
        done

        if [ "$ready" -ne 1 ]; then
            echo "FAIL: FreeRADIUS startup"
            exit 1
        fi

        sh /hf-test/test_reconnect.sh
        sh /hf-test/test_recovery.sh
        sh /hf-test/test_failures.sh
        sh /hf-test/test_db_failure.sh
    '

echo "PASS: RADIUS integration stage 6"
echo "PASS: RADIUS integration stage 7"
echo "PASS: RADIUS integration stage 8A"
echo "PASS: RADIUS integration stage 8B"
echo "PASS: All planned RADIUS integration stages"
