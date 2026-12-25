#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
PANEL="$ROOT/tests/integration/panel"
RADIUS="$ROOT/tests/integration/freeradius"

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

echo "=== HotspotForge Panel-to-RADIUS Integration ==="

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

[ "$ready" -eq 1 ] || {
    echo "FAIL: PostgreSQL startup"
    exit 1
}

run_sql_file() {
    docker exec -i "$PG_CONTAINER" \
        psql -X -q -v ON_ERROR_STOP=1 \
        -U postgres -d "$DB" < "$1"
}

run_sql_file "$ROOT/database/bootstrap_roles.sql"
run_sql_file "$ROOT/database/schema.sql"
run_sql_file "$ROOT/database/permissions.sql"

run_sql_file "$PANEL/bootstrap_test_user.sql"
run_sql_file "$RADIUS/bootstrap_test_user.sql"
run_sql_file "$PANEL/test_plans.sql"

echo "Generating RADIUS configurations..."

python3 "$ROOT/checks/render_radius.py" \
    --listen-ip 127.0.0.1 \
    --accounting-listen-ip 127.0.0.1 \
    --nas-ip 192.0.2.6 \
    --packet-source-ip 127.0.0.1 \
    --recovery-client-ip 192.0.2.6

echo "Creating voucher through restricted PHP backend..."

CREDENTIALS=$(docker run --rm \
    --network "container:$PG_CONTAINER" \
    -v "$PANEL:/hf-panel:ro" \
    hotspotforge-panel:test \
    php /hf-panel/issue_e2e.php)

echo "PASS: Voucher created through PHP"

echo "Authenticating generated voucher..."

printf '%s\n' "$CREDENTIALS" | docker run --rm -i \
    --network "container:$PG_CONTAINER" \
    -v "$RADIUS:/hf-test:ro" \
    -v "$PANEL:/hf-panel:ro" \
    -v "$ROOT/lab/generated/radius:/hf-generated:ro" \
    hotspotforge-freeradius:test \
    sh /hf-panel/test_radius_e2e.sh

unset CREDENTIALS

echo "Verifying final PostgreSQL state..."

RESULT=$(docker exec "$PG_CONTAINER" \
    psql -X -At -v ON_ERROR_STOP=1 \
    -U postgres -d "$DB" -c "
        SELECT CASE WHEN count(*) = 1
        THEN 'PASS' ELSE 'FAIL' END
        FROM cafe_core.vouchers v
        JOIN cafe_radius.admitted_vouchers a
            ON a.username = v.username
        JOIN cafe_radius.quota_grants g
            ON g.username = v.username
        WHERE v.profile = 'CAFE-1H'
          AND v.enabled
          AND v.quota_bytes = 500000000
          AND v.activated_at IS NOT NULL
          AND v.expires_at - v.activated_at
              = interval '1 hour'
          AND g.granted_bytes = 500000000
          AND g.closed_at IS NULL;
    ")

[ "$RESULT" = "PASS" ] || {
    echo "FAIL: Unexpected voucher state"
    exit 1
}

echo "PASS: Voucher activation verified"
echo "PASS: Original quota verified"
echo "PASS: One-hour validity verified"
echo "PASS: Open quota reservation verified"
echo "PASS: PHP-to-PostgreSQL-to-RADIUS integration"
