#!/usr/bin/env bash
set -euo pipefail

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

if ! d container inspect "$NAME" >/dev/null 2>&1; then
    echo "No HotspotForge demo container found."
    exit 0
fi

ID="$(d inspect --format '{{.Id}}' "$NAME")"
LABEL="$(d inspect --format '{{index .Config.Labels "org.hotspotforge.purpose"}}' "$ID")"

if [[ "$LABEL" != "local-demo" ]]; then
    echo "BLOCKED: Container was not created by the demo launcher."
    exit 2
fi

if [[ "${1:-}" != "--remove-demo-data" ]]; then
    echo "This operation removes the demo container and its data."
    echo "Usage: bash demo/stop.sh --remove-demo-data"
    exit 2
fi


d stop --timeout 30 "$ID"
d rm "$ID"

echo "HOTSPOTFORGE DEMO REMOVED"
