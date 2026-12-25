#!/bin/bash

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"

IMAGE=hotspotforge-ubuntu:test

docker image inspect "$IMAGE" >/dev/null

docker run --rm \
    --network none \
    --user 0:0 \
    -e HF_E2E_TEST=1 \
    -v "$ROOT:/project:ro" \
    --workdir /project \
    --entrypoint /bin/bash \
    "$IMAGE" \
    /project/tests/integration/ubuntu/inside_e2e.sh
