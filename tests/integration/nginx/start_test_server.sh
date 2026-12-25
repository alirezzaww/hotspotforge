#!/usr/bin/env bash
set -euo pipefail

install -d -m 700 /etc/hotspotforge/tls

openssl req -x509 -newkey rsa:2048 \
    -nodes -days 1 \
    -subj "/CN=panel.hotspotforge.test" \
    -addext "subjectAltName=DNS:panel.hotspotforge.test" \
    -keyout /etc/hotspotforge/tls/panel.key \
    -out /etc/hotspotforge/tls/panel.crt \
    >/tmp/openssl.log 2>&1

chmod 600 /etc/hotspotforge/tls/panel.key

install -m 644 /rendered/nginx.conf \
    /etc/nginx/sites-enabled/hotspotforge.conf

install -m 600 /rendered/php-fpm.conf \
    /etc/php/8.1/fpm/pool.d/hotspotforge.conf

POOL=/etc/php/8.1/fpm/pool.d/hotspotforge.conf

# Adapt only the disposable integration environment.
sed -i \
    -e 's/hotspotforge_panel.password/hf_panel_test.password/g' \
    -e 's/= hotspotforge_panel$/= hf_panel_test/' \
    -e 's/= hotspotforge$/= hotspotforge_panel_test/' \
    "$POOL"

php <<'PHP'
<?php
$dir = '/etc/hotspotforge/secrets/';

file_put_contents(
    $dir . 'admin.hash',
    password_hash(
        'hotspotforge-test-password',
        PASSWORD_DEFAULT
    )
);

file_put_contents(
    $dir . 'hf_panel_test.password',
    'hf-panel-disposable-test-only'
);

file_put_contents(
    $dir . 'rate.key',
    random_bytes(32)
);
PHP

chown root:hotspotforge-panel \
    /etc/hotspotforge/secrets/*

chmod 640 /etc/hotspotforge/secrets/*

install -d -m 700 \
    -o hotspotforge-panel \
    -g hotspotforge-panel \
    /var/lib/hotspotforge/panel

nginx -t
php-fpm8.1 -t

php-fpm8.1 -D

test -S /run/php/hotspotforge.sock

echo "PASS: Test server initialized"

exec nginx -g 'daemon off;'
