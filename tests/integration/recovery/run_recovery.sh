#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"

DB=hotspotforge
WORK=$(mktemp -d)
PG_CONTAINER=""

cleanup() {
    if [ -n "$PG_CONTAINER" ]; then
        docker rm -f "$PG_CONTAINER" >/dev/null 2>&1 || true
    fi

    rm -rf "$WORK"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "=== HotspotForge Recovery Integration ==="

python3 "$ROOT/checks/render_database.py" \
    --config "$ROOT/routeros/config.example.json" \
    --output "$WORK/schema.sql"

PG_CONTAINER=$(docker run -d --rm \
    --network none \
    -e POSTGRES_PASSWORD=hf-recovery-disposable-admin \
    -e POSTGRES_DB="$DB" \
    postgres:14)

ready=0

for i in $(seq 1 40); do
    if docker exec "$PG_CONTAINER" \
        pg_isready -h 127.0.0.1 \
        -U postgres -d "$DB" >/dev/null 2>&1
    then
        ready=1
        break
    fi

    sleep 1
done

[ "$ready" -eq 1 ]

run_sql() {
    docker exec -i "$PG_CONTAINER" \
        psql -X -q -v ON_ERROR_STOP=1 \
        -U postgres -d "$DB" < "$1"
}

run_sql "$ROOT/database/bootstrap_roles.sql"
run_sql "$WORK/schema.sql"
run_sql "$ROOT/database/permissions.sql"
run_sql "$ROOT/deploy/postgresql/service_accounts.sql"

echo "PASS: Rendered database installed"

run_sql "$ROOT/tests/integration/recovery/test_permissions.sql"

echo "PASS: Recovery database permissions verified"

echo "Creating recovery test fixture..."

run_sql "$ROOT/tests/integration/recovery/seed_logout.sql"

run_sql "$ROOT/tests/integration/recovery/test_candidates.sql"

echo "PASS: Recovery candidate integration"

echo "Testing verified logout recovery..."

run_sql "$ROOT/tests/integration/recovery/test_verified_logout.sql"

echo "PASS: Verified logout database integration"


echo "Enforcing SCRAM authentication for Recovery..."

docker exec -u postgres "$PG_CONTAINER" sh -eu -c '
    HBA="$PGDATA/pg_hba.conf"
    cp "$HBA" "$HBA.pre-recovery"

    {
        echo "host hotspotforge hotspotforge_recovery 127.0.0.1/32 scram-sha-256"
        echo "host hotspotforge hotspotforge_evidence 127.0.0.1/32 scram-sha-256"
        cat "$HBA.pre-recovery"
    } > "$HBA.new"

    chmod 600 "$HBA.new"
    mv "$HBA.new" "$HBA"

    pg_ctl reload -D "$PGDATA"
'

docker exec "$PG_CONTAINER" \
    psql -X -v ON_ERROR_STOP=1 \
    -U postgres -d "$DB" \
    -c "SELECT line_number, type, database, user_name, address, auth_method, error FROM pg_hba_file_rules ORDER BY line_number"


echo "Testing real Recovery authentication..."

HF_TEST_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_hex(32))')

printf "ALTER ROLE hotspotforge_recovery LOGIN PASSWORD '%s';\n" "$HF_TEST_PASSWORD" |
    docker exec -i "$PG_CONTAINER"         psql -X -q -v ON_ERROR_STOP=1         -U postgres -d "$DB"

printf '%s\n' "$HF_TEST_PASSWORD" |
    docker run --rm -i         --network "container:$PG_CONTAINER"         --mount "type=bind,source=$ROOT/services,target=/opt/hotspotforge/services,readonly"         --mount "type=bind,source=$ROOT/tests/integration/recovery,target=/opt/hotspotforge/tests,readonly"         hotspotforge-recovery:test         /opt/hotspotforge/tests/test_authentication.py


echo "Testing Python Recovery Engine..."

printf '%s\n' "$HF_TEST_PASSWORD" |
    docker run --rm -i \
        --network "container:$PG_CONTAINER" \
        --mount "type=bind,source=$ROOT/services,target=/opt/hotspotforge/services,readonly" \
        --mount "type=bind,source=$ROOT/tests/integration/recovery,target=/opt/hotspotforge/tests,readonly" \
        hotspotforge-recovery:test \
        /opt/hotspotforge/tests/test_engine.py

echo "PASS: Python Recovery Engine integration"


echo "Testing Recovery Scanner..."

customer_state() {
    docker exec "$PG_CONTAINER" \
        psql -X -qAt -v ON_ERROR_STOP=1 \
        -U postgres -d "$DB" \
        -c "SELECT md5(COALESCE(jsonb_agg(to_jsonb(v) ORDER BY username)::text, '[]')) FROM cafe_core.vouchers v" \
        -c "SELECT md5(COALESCE(jsonb_agg(to_jsonb(a) ORDER BY radacctid)::text, '[]')) FROM cafe_accounting.radacct a" \
        -c "SELECT md5(COALESCE(jsonb_agg(to_jsonb(g) ORDER BY grant_id)::text, '[]')) FROM cafe_radius.quota_grants g"
}

STATE_BEFORE=$(customer_state)

printf '%s\n' "$HF_TEST_PASSWORD" |
    docker run --rm -i \
        --network "container:$PG_CONTAINER" \
        --mount "type=bind,source=$ROOT/services,target=/opt/hotspotforge/services,readonly" \
        --mount "type=bind,source=$ROOT/tests/integration/recovery,target=/opt/hotspotforge/tests,readonly" \
        hotspotforge-recovery:test \
        /opt/hotspotforge/tests/test_scanner.py

STATE_AFTER=$(customer_state)

if [ "$STATE_BEFORE" != "$STATE_AFTER" ]; then
    echo "FAIL: Scanner modified customer state" >&2
    exit 1
fi

echo "PASS: Voucher state unchanged"
echo "PASS: Accounting history unchanged"
echo "PASS: Quota grants unchanged"
echo "PASS: Recovery Scanner integration"

unset HF_TEST_PASSWORD

echo "PASS: Recovery authentication integration"

echo "Testing voucher authorization after recovery..."

run_sql "$ROOT/tests/integration/recovery/test_reauthentication.sql"

echo "PASS: Voucher authorization after recovery"

echo "Testing RouterOS response parser..."

docker run --rm \
    --network none \
    --mount "type=bind,source=$ROOT/services,target=/opt/hotspotforge/services,readonly" \
    --mount "type=bind,source=$ROOT/tests/integration/recovery,target=/opt/hotspotforge/tests,readonly" \
    hotspotforge-recovery:test \
    /opt/hotspotforge/tests/test_router_parser.py

echo "PASS: RouterOS parser integration"

echo "Testing VPN Evidence Service..."

HF_EVIDENCE_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_hex(32))')

printf "ALTER ROLE hotspotforge_evidence LOGIN PASSWORD '%s';\n" "$HF_EVIDENCE_PASSWORD" |
    docker exec -i "$PG_CONTAINER" \
        psql -X -q -v ON_ERROR_STOP=1 \
        -U postgres -d "$DB"

printf '%s\n' "$HF_EVIDENCE_PASSWORD" |
    docker run --rm -i \
        --network "container:$PG_CONTAINER" \
        --mount "type=bind,source=$ROOT/services,target=/opt/hotspotforge/services,readonly" \
        --mount "type=bind,source=$ROOT/tests/integration/recovery,target=/opt/hotspotforge/tests,readonly" \
        hotspotforge-recovery:test \
        /opt/hotspotforge/tests/test_vpn_evidence.py

unset HF_EVIDENCE_PASSWORD

run_sql "$ROOT/tests/integration/recovery/test_evidence_permissions.sql"

echo "PASS: VPN Evidence Service integration"
