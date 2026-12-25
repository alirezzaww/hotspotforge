#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

python3 "$ROOT/checks/render_nginx.py" \
    --hostname panel.hotspotforge.test \
    --certificate /etc/hotspotforge/tls/panel.crt \
    --private-key /etc/hotspotforge/tls/panel.key \
    --output "$TMP/rendered"

docker run --rm --network none \
    -v "$TMP/rendered:/rendered:ro" \
    hotspotforge-nginx:test sh -ec '

    echo "=== Generate test TLS certificate ==="

    install -d -m 700 /etc/hotspotforge/tls

    openssl req -x509 -newkey rsa:2048 \
        -nodes -days 1 \
        -subj "/CN=panel.hotspotforge.test" \
        -addext "subjectAltName=DNS:panel.hotspotforge.test" \
        -keyout /etc/hotspotforge/tls/panel.key \
        -out /etc/hotspotforge/tls/panel.crt \
        > /tmp/openssl.log 2>&1

    chmod 600 /etc/hotspotforge/tls/panel.key

    echo "=== Install configurations ==="

    install -m 644 /rendered/nginx.conf \
        /etc/nginx/sites-enabled/hotspotforge.conf

    install -m 600 /rendered/php-fpm.conf \
        /etc/php/8.1/fpm/pool.d/hotspotforge.conf

    echo "=== Validate Nginx ==="
    nginx -t

    echo "=== Validate PHP-FPM ==="
    php-fpm8.1 -t

    echo "=== Start PHP-FPM ==="
    php-fpm8.1 -D

    test -S /run/php/hotspotforge.sock

    echo "=== Socket permissions ==="

    stat -c "%a %U:%G %n" \
        /run/php/hotspotforge.sock

    test "$(stat -c %a /run/php/hotspotforge.sock)" = 660
    test "$(stat -c %U /run/php/hotspotforge.sock)" = www-data
    test "$(stat -c %G /run/php/hotspotforge.sock)" = www-data

    echo "PASS: PHP-FPM socket verified"

    echo "=== Start Nginx ==="
    nginx

    echo "=== Test HTTPS redirect ==="

    curl --noproxy "*" \
        --cacert /etc/hotspotforge/tls/panel.crt \
        --resolve panel.hotspotforge.test:443:127.0.0.1 \
        --silent --show-error \
        --output /dev/null \
        --write-out "%{http_code}\n" \
        "https""://panel.hotspotforge.test/" \
        > /tmp/http-status

    test "$(cat /tmp/http-status)" = 302

    echo "PASS: Nginx HTTPS response"
    echo "ALL NGINX CONFIGURATION TESTS PASSED"
'
