#!/bin/bash
set -euo pipefail
umask 077

test -f /.dockerenv

test "${HF_E2E_TEST:-}" = "1"
test "$(id -u)" = "0"
test ! -e /tmp/hf-deployment

cd /project

BUNDLE=/tmp/hf-deployment

echo "=== 1. Build deployment ==="

printf "%s\n%s\n" "$HF_TEST_ADMIN_PASSWORD" "$HF_TEST_ADMIN_PASSWORD" | python3 installer/build.py \
    --config routeros/config.example.json \
    --output "$BUNDLE" \
    --queries /etc/freeradius/3.0/mods-config/sql/main/postgresql/queries.conf \
    --hostname panel.hotspotforge.test \
    --certificate /etc/hotspotforge/tls/panel.crt \
    --private-key /etc/hotspotforge/tls/panel.key

echo "=== 2. Accounts and permissions ==="

python3 - <<'PY'
import sys
import pwd
import subprocess

sys.path.insert(0, "/project/installer")

from service_accounts import ACCOUNTS
from bundle_ownership import apply_bundle_ownership
from directory_permissions import apply_directories

for user in ACCOUNTS:
    try:
        pwd.getpwnam(user)
    except KeyError:
        subprocess.run([
            "useradd", "--system", "--user-group",
            "--no-create-home",
            "--shell", "/usr/sbin/nologin", user
        ], check=True)

assert apply_bundle_ownership("/tmp/hf-deployment") == 67
assert apply_directories("/tmp/hf-deployment") == 8
PY

echo "=== 3. PostgreSQL ==="

PG=/etc/postgresql/14/main

cp "$PG/postgresql.conf" /tmp/postgresql.original.conf
cp "$PG/pg_hba.conf" /tmp/pg_hba.original.conf

install -o postgres -g postgres -m 600 \
    "$BUNDLE$PG/postgresql.conf" \
    "$PG/conf.d/hotspotforge.conf"

install -o postgres -g postgres -m 600 \
    "$BUNDLE$PG/pg_hba.conf" \
    "$PG/pg_hba.conf"

pg_ctlcluster 14 main start
pg_isready

python3 tests/integration/ubuntu/test_database_lifecycle.py

runuser -u postgres -- createdb hotspotforge

python3 - <<'PY'
import sys

sys.path.insert(0, "/project/installer")

from install_database import install_atomic, postgres_atomic_executor

import runpy

runpy.run_path(
    "/project/tests/integration/ubuntu/test_atomic_database.py",
    run_name="__main__"
)

install_atomic(
    "/tmp/hf-deployment/private-staging",
    postgres_atomic_executor
)
PY

echo "PASS: Database and default plans"

echo "=== 4. Install managed files ==="

python3 - <<'PY'
import json
import shutil
import os
import pwd
import re
from pathlib import Path

root = Path("/tmp/hf-deployment")

plan = json.loads(
    Path("/project/installer/filesystem-plan.json").read_text()
)

import sys
sys.path.insert(0, "/project/installer")

from directory_permissions import apply_directories

for item in plan:
    pass

manifest = json.loads(
    (root / "deployment-manifest.json").read_text()
)

os.umask(0o022)

for name in manifest:
    if name.startswith("etc/postgresql/"):
        continue

    source = root / name
    target = Path("/") / name

    assert source.is_file()
    assert not source.is_symlink()
    assert not target.is_symlink()

    target.parent.mkdir(parents=True, exist_ok=True)

    shutil.copy2(source, target)

    st = source.stat()

    os.chown(target, st.st_uid, st.st_gid)
    os.chmod(target, st.st_mode & 0o777)

    print("PASS:", name)

for name in [
    "hotspotforge-auth",
    "hotspotforge-accounting"
]:
    path = Path("/etc/freeradius/3.0/sites-available") / name

    content, count = re.subn(
        r"(?m)^(\s*ipaddr\s*=\s*)192\.0\.2\.1\s*$",
        r"\g<1>127.0.0.1",
        path.read_text()
    )

    assert count == 1
    path.write_text(content)
PY


if [[ "${HF_DEMO:-}" == "1" ]]; then
    python3 - <<'PY_RADIUS'
from pathlib import Path
import re

path = Path("/etc/freeradius/3.0/clients.conf")

content, count = re.subn(
    r"(?m)^(\s*ipaddr\s*=\s*)192\.0\.2\.6\s*$",
    r"\g<1>127.0.0.1",
    path.read_text()
)

assert count == 1

path.write_text(content)

print("PASS: Local RADIUS simulator configured")
PY_RADIUS
fi

echo "=== 5. FreeRADIUS ==="

BASE=/etc/freeradius/3.0

ln -sfn ../mods-available/sql "$BASE/mods-enabled/sql"

for SITE in hotspotforge-auth hotspotforge-accounting
do
    ln -sfn "../sites-available/$SITE" \
        "$BASE/sites-enabled/$SITE"
done

rm -f "$BASE/sites-enabled/default"
rm -f "$BASE/sites-enabled/inner-tunnel"
rm -f "$BASE/mods-enabled/eap"

freeradius -C >/tmp/hf-radius-check.log 2>&1
freeradius

echo "PASS: FreeRADIUS started"

echo "=== 6. Nginx and PHP-FPM ==="

install -d -m 755 \
    /opt/hotspotforge \
    /etc/hotspotforge \
    /var/lib/hotspotforge \
    /run/php

chmod 711 /etc/hotspotforge/secrets

install -d -o hotspotforge-panel \
    -g hotspotforge-panel -m 700 \
    /var/lib/hotspotforge/sessions \
    /var/lib/hotspotforge/panel

install -d -m 700 /etc/hotspotforge/tls

TLS_SAN="DNS:panel.hotspotforge.test"

if [[ "${HF_DEMO:-}" == "1" ]]; then
    TLS_SAN="${TLS_SAN},DNS:localhost,IP:127.0.0.1"
fi

openssl req -x509 -newkey rsa:2048 \
    -nodes -days 1 \
    -subj "/CN=panel.hotspotforge.test" \
    -addext "subjectAltName=${TLS_SAN}" \
    -keyout /etc/hotspotforge/tls/panel.key \
    -out /etc/hotspotforge/tls/panel.crt \
    >/tmp/hf-tls.log 2>&1

chmod 600 /etc/hotspotforge/tls/panel.key

rm -f /etc/nginx/sites-enabled/default
rm -f /etc/php/8.1/fpm/pool.d/www.conf

ln -sfn ../sites-available/hotspotforge \
    /etc/nginx/sites-enabled/hotspotforge

nginx -t
if [[ "${HF_DEMO:-}" == "1" ]]; then
    echo >> /etc/php/8.1/fpm/pool.d/hotspotforge.conf
    echo 'env[HF_DEMO] = 1' >> /etc/php/8.1/fpm/pool.d/hotspotforge.conf
fi

php-fpm8.1 -t

php-fpm8.1 -D
nginx

test -S /run/php/hotspotforge.sock

echo "=== 7. Runtime verification ==="

pg_isready
ss -lnt
ss -lun

echo "ALL CORE DEPLOYMENT STEPS PASSED"
