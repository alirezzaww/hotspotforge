#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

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

d() {
    docker --context "$CONTEXT" "$@"
}

ENDPOINT="$(d context inspect "$CONTEXT" --format '{{.Endpoints.docker.Host}}')"

case "$ENDPOINT" in
    unix://*)
        ;;
    *)
        echo "BLOCKED: Docker endpoint is not local"
        exit 2
        ;;
esac

NAME="hotspotforge-demo"
NET="hotspotforge-demo-net"

if d container inspect "$NAME" >/dev/null 2>&1; then
    echo "BLOCKED: A container with the demo name already exists."
    d ps -a --filter "name=^/${NAME}$"
    exit 2
fi

if ! d network inspect "$NET" >/dev/null 2>&1; then
    d network create --driver bridge \
        --label org.hotspotforge.purpose=local-demo "$NET"
fi

NET_ID="$(d network inspect --format '{{.Id}}' "$NET")"
NET_INFO="$(d network inspect --format '{{.Driver}} {{.Internal}} {{index .Labels "org.hotspotforge.purpose"}}' "$NET_ID")"

if [[ "$NET_INFO" != "bridge false local-demo" ]]; then
    echo "BLOCKED: Unexpected demo network configuration"
    exit 2
fi

if ! d image inspect hotspotforge-ubuntu:test >/dev/null 2>&1; then
    echo "Building FreeRADIUS image..."
    d build -f tests/integration/freeradius/Dockerfile -t hotspotforge-freeradius:test .

    echo "Building Ubuntu image..."
    d build -f tests/integration/ubuntu/Dockerfile -t hotspotforge-ubuntu:test .
fi

d run -d \
    --name "$NAME" \
    --label org.hotspotforge.purpose=local-demo \
    --network "$NET_ID" \
    --publish 127.0.0.1:8443:443 \
    --user 0:0 \
    -e HF_DEMO=1 \
    -v "$ROOT:/project:ro" \
    --workdir /project \
    --entrypoint /bin/bash \
    hotspotforge-ubuntu:test \
    /project/demo/inside_demo.sh

CONTAINER_ID="$(d inspect --format '{{.Id}}' "$NAME")"

CERT="$(mktemp)"
trap 'rm -f "$CERT"' EXIT

DEMO_URL="$(printf 'https%s127.0.0.1:8443/login.php' '://')"

echo "Waiting for HotspotForge..."

for ((i=0; i<180; i++)); do
    if [[ "$(d inspect --format '{{.State.Running}}' "$CONTAINER_ID")" != "true" ]]; then
        echo "ERROR: Demo container stopped"
        exit 1
    fi

    if d exec "$CONTAINER_ID" test -s /tmp/hf-demo-password 2>/dev/null &&
        d exec "$CONTAINER_ID" cat /etc/hotspotforge/tls/panel.crt > "$CERT" 2>/dev/null &&
        [[ "$(curl --noproxy '*' --cacert "$CERT" -sS --max-time 5 -o /dev/null -w '%{http_code}' "$DEMO_URL" 2>/dev/null)" == "200" ]]; then
        echo "HOTSPOTFORGE DEMO READY"
        printf 'Dashboard: https%slocalhost:8443/login.php\n' '://'
        echo "Retrieve the admin password with:"
        echo "docker --context $CONTEXT exec $NAME cat /tmp/hf-demo-password"
        exit 0
    fi

    sleep 2
done

echo "ERROR: Demo startup timed out"
exit 1
