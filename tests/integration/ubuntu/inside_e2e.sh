#!/bin/bash

set -euo pipefail
umask 077

test -f /.dockerenv
test "${HF_E2E_TEST:-}" = "1"
test "$(id -u)" = "0"

cd /project

export HF_TEST_ADMIN_PASSWORD
HF_TEST_ADMIN_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"

bash tests/integration/ubuntu/deploy_core.sh

echo "=== HTTPS panel integration ==="

python3 - <<'PY'
from pathlib import Path

source = Path("tests/integration/panel/test_web.php")
content = source.read_text()

old = "'hotspotforge-test-password'"
new = "getenv('HF_TEST_ADMIN_PASSWORD')"

assert content.count(old) == 2

target = Path("/tmp/hf-test-web.php")
target.write_text(content.replace(old, new))
target.chmod(0o600)
PY

export HF_TEST_HTTPS=1
export HF_TEST_DB_OUTAGE=0

php /tmp/hf-test-web.php

unset HF_TEST_ADMIN_PASSWORD

echo "PASS: Automated HTTPS panel integration"

echo "=== RADIUS lifecycle integration ==="

python3 tests/integration/ubuntu/test_radius_e2e.py

echo "=== Transactional deployment integration ==="

python3 tests/integration/ubuntu/test_transactional_deployment.py

echo "ALL HOTSPOTFORGE CORE E2E TESTS PASSED"
