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

echo "=== HotspotForge Web Panel Integration ==="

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


WEBROOT=$(mktemp -d)
WEB_CONTAINER=""

cleanup_web() {
    if [ -n "$WEB_CONTAINER" ]; then
        docker rm -f "$WEB_CONTAINER" >/dev/null 2>&1 || true
    fi

    rm -rf "$WEBROOT"
    cleanup
}

trap cleanup_web EXIT

"$TEST_DIR/prepare_webroot.sh" "$WEBROOT"

echo "Starting isolated PHP web server..."

WEB_CONTAINER=$(docker run -d --rm \
    --network "container:$PG_CONTAINER" \
    --read-only \
    --tmpfs /tmp \
    --tmpfs /sessions \
    --tmpfs /secrets:mode=0700 \
    --tmpfs /state:mode=0700 \
    -e HF_DB_HOST=127.0.0.1 \
    -e HF_DB_PORT=5432 \
    -e HF_DB_NAME="$DB" \
    -e HF_DB_USER=hf_panel_test \
    -e HF_DB_PASSWORD_FILE=/secrets/db.password \
    -e HF_ADMIN_PASSWORD_HASH_FILE=/secrets/admin.hash \
    -e HF_RATE_SECRET_FILE=/secrets/rate.key \
    -e HF_RATE_DB_PATH=/state/rate.sqlite \
    -v "$WEBROOT:/app:ro" \
    -v "$TEST_DIR:/hf-test:ro" \
    hotspotforge-panel:test \
    sh -ec '
        php -r '\''
            file_put_contents(
                "/secrets/admin.hash",
                password_hash(
                    "hotspotforge-test-password",
                    PASSWORD_DEFAULT
                )
            );

            file_put_contents(
                "/secrets/db.password",
                "hf-panel-disposable-test-only"
            );

            file_put_contents(
                "/secrets/rate.key",
                random_bytes(32)
            );
        '\''

        exec php \
            -d session.save_path=/sessions \
            -S 127.0.0.1:8080 \
            -t /app
    ')

ready=0

for i in $(seq 1 30); do
    if docker exec "$WEB_CONTAINER" php -r \
        'exit(@file_get_contents("http://127.0.0.1:8080/login.php") === false ? 1 : 0);'
    then
        ready=1
        break
    fi

    sleep 1
done

[ "$ready" -eq 1 ] || {
    echo "FAIL: PHP web server startup"
    exit 1
}


echo "Testing database connection failure..."

docker exec "$PG_CONTAINER" \
    psql -X -v ON_ERROR_STOP=1 \
    -U postgres -d "$DB" \
    -c "ALTER ROLE hf_panel_test NOLOGIN;" \
    -c "SELECT pg_terminate_backend(pid)
        FROM pg_stat_activity
        WHERE usename = 'hf_panel_test';"

docker exec -e HF_TEST_DB_OUTAGE=1 \
    "$WEB_CONTAINER" php /hf-test/test_web.php

RESULT=$(docker exec "$PG_CONTAINER" \
    psql -X -At -v ON_ERROR_STOP=1 \
    -U postgres -d "$DB" \
    -c "SELECT count(*) FROM cafe_core.vouchers;")

[ "$RESULT" = "0" ] || {
    echo "FAIL: Voucher created during database failure"
    exit 1
}

echo "PASS: No voucher created during database failure"

docker exec "$PG_CONTAINER" \
    psql -X -v ON_ERROR_STOP=1 \
    -U postgres -d "$DB" \
    -c "ALTER ROLE hf_panel_test LOGIN;"

echo "PASS: Database access restored"

echo "Testing staff web workflow..."

docker exec "$WEB_CONTAINER" \
    php /hf-test/test_web.php

echo "Verifying database state..."

RESULT=$(docker exec "$PG_CONTAINER" \
    psql -X -At -v ON_ERROR_STOP=1 \
    -U postgres -d "$DB" -c "
        SELECT CASE WHEN count(*) = 1
        THEN 'PASS' ELSE 'FAIL' END
        FROM cafe_core.vouchers v
        JOIN cafe_radius.admitted_vouchers a
            ON a.username = v.username
        WHERE v.enabled
          AND v.profile = 'CAFE-1H'
          AND v.quota_bytes = 500000000
          AND v.activated_at IS NULL
          AND v.expires_at IS NULL;
    ")

[ "$RESULT" = "PASS" ] || {
    echo "FAIL: Unexpected voucher state"
    exit 1
}

echo "PASS: Exactly one admitted unused voucher"
echo "PASS: Web panel database integration"
