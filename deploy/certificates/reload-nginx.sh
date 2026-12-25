#!/usr/bin/env bash

set -euo pipefail

/usr/sbin/nginx -t

/usr/bin/systemctl reload nginx.service

echo "PASS: Nginx certificate reload completed"
