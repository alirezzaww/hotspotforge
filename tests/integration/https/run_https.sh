#!/bin/sh
set -eu

cd "$(dirname "$0")/../../.."

PROJECT="$PWD"
WEBROOT=$(mktemp -d)
NETWORK="hf-https-$$"
PHP_CONTAINER="hf-php-$$"
CADDY_CONTAINER="hf-caddy-$$"

cleanup() {
    rm -rf "$WEBROOT"
    docker rm -f "$CADDY_CONTAINER" "$PHP_CONTAINER" >/dev/null 2>&1 || true
    docker network rm "$NETWORK" >/dev/null 2>&1 || true
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"$PROJECT/tests/integration/panel/prepare_webroot.sh" "$WEBROOT"

docker network create "$NETWORK" >/dev/null

docker run -d --rm \
    --name "$PHP_CONTAINER" \
    --network "$NETWORK" \
    --network-alias php \
    --read-only \
    --tmpfs /tmp \
    --tmpfs /sessions \
    --tmpfs /secrets:mode=0700 \
    --tmpfs /state:mode=0700 \
    -e HF_ADMIN_PASSWORD_HASH_FILE=/secrets/admin.hash \
    -e HF_RATE_SECRET_FILE=/secrets/rate.key \
    -e HF_RATE_DB_PATH=/state/rate.sqlite \
    -v "$WEBROOT:/app:ro" \
    -w /app \
    hotspotforge-panel:test \
    sh -ec '
        php -r '\''file_put_contents("/secrets/admin.hash", password_hash("hotspotforge-test-password", PASSWORD_DEFAULT));'\''
        php -r '\''file_put_contents("/secrets/rate.key", random_bytes(32));'\''
        exec php -d session.save_path=/sessions -S 0.0.0.0:8080 -t /app
    ' >/dev/null

docker run -d --rm \
    --name "$CADDY_CONTAINER" \
    --network "$NETWORK" \
    --read-only \
    --tmpfs /tmp \
    --tmpfs /data \
    --tmpfs /config \
    -p 127.0.0.1:18443:8443 \
    -v "$PROJECT/tests/integration/https/Caddyfile:/etc/caddy/Caddyfile:ro" \
    caddy:2 >/dev/null

echo "Waiting for HTTPS..."

READY=0
i=0

while [ "$i" -lt 30 ]; do
    if curl --noproxy '*' -k -fsS \
        https://localhost:18443/login.php \
        -o /dev/null 2>/dev/null; then
        READY=1
        break
    fi

    i=$((i + 1))
    sleep 1
done

if [ "$READY" -ne 1 ]; then
    echo "ERROR: HTTPS did not become ready"
    docker logs "$CADDY_CONTAINER" 2>&1 | tail -n 25
    exit 1
fi

echo "Running HTTPS integration tests..."

if [ "${HF_TEST_SUITE:-standard}" = "rate-limit" ]; then
    PYTHONPATH=tests/integration python3 -m unittest \
        test_panel_https.PanelHTTPSTests.test_rate_limit_after_five_failures -v
else
    PYTHONPATH=tests/integration python3 -m unittest \
        test_panel_https.PanelHTTPSTests.test_invalid_password \
        test_panel_https.PanelHTTPSTests.test_login_and_session \
        test_panel_https.PanelHTTPSTests.test_logout_rejects_missing_csrf \
        test_panel_https.PanelHTTPSTests.test_successful_logout -v
fi

echo "HTTPS integration tests completed."
