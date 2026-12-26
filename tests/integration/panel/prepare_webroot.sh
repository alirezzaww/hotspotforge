#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"

DEST="${1:?Temporary webroot required}"

mkdir -p "$DEST/cafe-assets"

for file in auth.php settings.php translations.php login.php rate_limit.php cafe-pilot.php; do
    cp "$ROOT/panel/$file" "$DEST/$file"
done

for file in \
    staff.css \
    staff.js \
    print-a4.css \
    print-business.css \
    print-receipt58.css \
    print-receipt80.css
do
    cp "$ROOT/panel/cafe-assets/$file" \
       "$DEST/cafe-assets/$file"
done

echo "PASS: Isolated panel webroot prepared"
