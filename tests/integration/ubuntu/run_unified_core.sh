#!/bin/bash

set -euo pipefail
umask 077

test -f /.dockerenv
test "${HF_E2E_TEST:-}" = "1"
test "$(id -u)" = "0"
test ! -e /tmp/hf-deployment

cd /project

PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"

printf "%s\n%s\n" "$PASSWORD" "$PASSWORD" |
    python3 installer/build.py \
        --config routeros/config.example.json \
        --output /tmp/hf-deployment \
        --queries /etc/freeradius/3.0/mods-config/sql/main/postgresql/queries.conf \
        --hostname panel.hotspotforge.test \
        --certificate /etc/hotspotforge/tls/panel.crt \
        --private-key /etc/hotspotforge/tls/panel.key

unset PASSWORD

pg_ctlcluster 14 main start
pg_isready

python3 tests/integration/ubuntu/test_unified_core.py
