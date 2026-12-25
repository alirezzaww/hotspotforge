#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ "${1:-}" != "--i-understand-local-lab" ]]; then
    echo "Usage: bash lab/run_full_lab.sh --i-understand-local-lab"
    exit 2
fi

if [[ -n "${DOCKER_HOST:-}" || -n "${DOCKER_CONTEXT:-}" ]]; then
    echo "BLOCKED: External Docker configuration"
    exit 2
fi

CONTEXT="$(docker context show)"

case "$CONTEXT" in
    default|desktop-linux)
        ;;
    *)
        echo "BLOCKED: Unsupported Docker context"
        exit 2
        ;;
esac

ENDPOINT="$(docker context inspect "$CONTEXT" --format '{{.Endpoints.docker.Host}}')"

case "$ENDPOINT" in
    unix://*)
        ;;
    *)
        echo "BLOCKED: Docker endpoint is not a local Unix socket"
        exit 2
        ;;
esac

echo "=== HotspotForge: Unit Tests ==="
python3 -m unittest discover -s tests -p 'test_*.py'

echo "=== Building FreeRADIUS Image ==="
docker build -f tests/integration/freeradius/Dockerfile -t hotspotforge-freeradius:test .

echo "=== Building Ubuntu Image ==="
docker build -f tests/integration/ubuntu/Dockerfile -t hotspotforge-ubuntu:test .

echo "=== Running isolated E2E tests ==="
bash tests/integration/ubuntu/run_e2e.sh

echo "=== Running isolated VPN Guard tests ==="
bash tests/integration/ubuntu/run_vpn_guard.sh

echo "ALL HOTSPOTFORGE FULL LAB TESTS PASSED"
