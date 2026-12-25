#!/bin/sh
set -eu

cd "$(dirname "$0")/../.."

NAME="hotspotforge-http-test-$$"
PORT="${HF_TEST_PORT:-18082}"

cleanup() {
    docker stop "$NAME" >/dev/null 2>&1 || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

docker run -d --rm \
  --name "$NAME" \
  --network bridge \
  --read-only \
  --tmpfs /tmp \
  --tmpfs /sessions \
  --tmpfs /secrets:mode=0700 \
  --tmpfs /state:mode=0700 \
  -e HF_ADMIN_PASSWORD_HASH_FILE=/secrets/admin.hash \
  -e HF_RATE_SECRET_FILE=/secrets/rate.key \
  -e HF_RATE_DB_PATH=/state/rate.sqlite \
  -p "127.0.0.1:${PORT}:8080" \
  -v "$PWD/panel:/app:ro" \
  -w /app \
  php:8.2-cli \
  sh -c '
    php -r '\''file_put_contents(
      "/secrets/admin.hash",
      password_hash("hotspotforge-test-password", PASSWORD_DEFAULT)
    );'\''
    php -r '\''file_put_contents(
      "/secrets/rate.key",
      random_bytes(32)
    );'\''
    exec php -d session.save_path=/sessions       -S 0.0.0.0:8080 -t /app
  ' >/dev/null

echo "Waiting for PHP test server..."

ready=0
i=0
while [ "$i" -lt 30 ]; do
    if curl --noproxy '*' -fsS \
      "http://127.0.0.1:${PORT}/login.php" \
      -o /dev/null; then
        ready=1
        break
    fi
    i=$((i + 1))
    sleep 1
done

if [ "$ready" -ne 1 ]; then
    echo "ERROR: PHP server did not become ready"
    docker logs "$NAME"
    exit 1
fi

HF_TEST_BASE_URL="http://127.0.0.1:${PORT}" \
python3 -m unittest discover \
  -s tests/integration \
  -p 'test_panel_http.py' \
  -v
