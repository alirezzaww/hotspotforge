#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"

PG_CONTAINER=""
CLIENT_CONTAINER=""
WORK="$(mktemp -d)"

chmod 700 "$WORK"

cleanup() {
    if [ -n "$CLIENT_CONTAINER" ]; then
        docker rm -f "$CLIENT_CONTAINER" >/dev/null 2>&1 || true
    fi

    if [ -n "$PG_CONTAINER" ]; then
        docker rm -f "$PG_CONTAINER" >/dev/null 2>&1 || true
    fi

    rm -rf "$WORK"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "=== HotspotForge Backup Integration ==="

PG_CONTAINER="$(docker run -d --rm \
    --network none \
    -e POSTGRES_PASSWORD=disposable-test-only \
    -e POSTGRES_DB=hotspotforge \
    postgres:14)"

for i in $(seq 1 40); do
    if docker exec "$PG_CONTAINER" \
        pg_isready -h 127.0.0.1 -q; then
        break
    fi
    sleep 1
done

docker exec "$PG_CONTAINER" \
    pg_isready -h 127.0.0.1

run_sql() {
    docker exec -i "$PG_CONTAINER" \
        psql -X -q -v ON_ERROR_STOP=1 \
        -U postgres -d hotspotforge < "$1"
}

run_sql "$ROOT/database/bootstrap_roles.sql"
run_sql "$ROOT/database/schema.sql"
run_sql "$ROOT/database/permissions.sql"
run_sql "$ROOT/deploy/postgresql/service_accounts.sql"
run_sql "$ROOT/deploy/postgresql/backup_account.sql"

run_sql "$ROOT/tests/integration/recovery/seed_logout.sql"

echo "PASS: Database and customer fixture created"

docker exec -u postgres "$PG_CONTAINER" sh -c '
    file="$PGDATA/pg_hba.conf"
    {
        echo "host hotspotforge hotspotforge_backup 127.0.0.1/32 scram-sha-256"
        cat "$file"
    } > "$file.new"
    mv "$file.new" "$file"
    pg_ctl reload -D "$PGDATA"
'

PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"

printf "ALTER ROLE hotspotforge_backup LOGIN PASSWORD '%s';\n" "$PASSWORD" |
    docker exec -i "$PG_CONTAINER" \
        psql -X -q -v ON_ERROR_STOP=1 \
        -U postgres -d hotspotforge

CLIENT_CONTAINER="$(docker run -d --rm \
    --network "container:$PG_CONTAINER" \
    --mount "type=bind,source=$ROOT/services,target=/opt/hotspotforge/services,readonly" \
    --mount "type=bind,source=$ROOT/tests/integration/backup,target=/opt/hotspotforge/tests,readonly" \
    --entrypoint sleep \
    hotspotforge-recovery:test 600)"

printf '%s\n' "$PASSWORD" |
    docker exec -i "$CLIENT_CONTAINER" \
        python3 /opt/hotspotforge/tests/test_backup.py

unset PASSWORD

docker cp \
    "$CLIENT_CONTAINER:/tmp/hotspotforge-restore.dump" \
    "$WORK/restore.dump"

chmod 600 "$WORK/restore.dump"

docker cp "$WORK/restore.dump" \
    "$PG_CONTAINER:/tmp/restore.dump"

docker exec "$PG_CONTAINER" \
    createdb -U postgres hotspotforge_restored

docker exec "$PG_CONTAINER" \
    pg_restore \
    --exit-on-error \
    -U postgres \
    -d hotspotforge_restored \
    /tmp/restore.dump

echo "PASS: Actual PostgreSQL restore completed"

snapshot() {
    docker exec "$PG_CONTAINER" \
        psql -X -qAt -v ON_ERROR_STOP=1 \
        -U postgres -d "$1" \
        -c "SELECT md5(COALESCE(jsonb_agg(to_jsonb(v) ORDER BY username)::text, '[]')) FROM cafe_core.vouchers v" \
        -c "SELECT md5(COALESCE(jsonb_agg(to_jsonb(a) ORDER BY radacctid)::text, '[]')) FROM cafe_accounting.radacct a" \
        -c "SELECT md5(COALESCE(jsonb_agg(to_jsonb(g) ORDER BY grant_id)::text, '[]')) FROM cafe_radius.quota_grants g" \
        -c "SELECT md5(COALESCE(jsonb_agg(to_jsonb(c) ORDER BY username)::text, '[]')) FROM cafe_radius.credentials c"
}

ORIGINAL="$(snapshot hotspotforge)"
RESTORED="$(snapshot hotspotforge_restored)"

if [ "$ORIGINAL" != "$RESTORED" ]; then
    echo "FAIL: Restored customer data differs"
    exit 1
fi

echo "PASS: Voucher data preserved"
echo "PASS: Accounting history preserved"
echo "PASS: Quota grants preserved"
echo "PASS: Voucher credentials preserved"
echo "ALL BACKUP AND RESTORE TESTS PASSED"
