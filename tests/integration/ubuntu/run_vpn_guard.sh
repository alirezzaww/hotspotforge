#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"

IMAGE=hotspotforge-ubuntu:test

docker image inspect "$IMAGE" >/dev/null

docker run --rm \
    --network none \
    --cap-add NET_ADMIN \
    --user 0:0 \
    -e HF_E2E_TEST=1 \
    -e HF_ROUTER_VPN_IP=192.0.2.6 \
    -e HF_RADIUS_SERVER_IP=192.0.2.1 \
    -v "$ROOT:/project:ro" \
    --workdir /project \
    --entrypoint python3 \
    "$IMAGE" \
    /project/tests/integration/ubuntu/test_vpn_guard_runtime.py
