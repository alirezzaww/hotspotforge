#!/bin/sh
set -eu

BASE=/etc/freeradius/3.0
STAGE=/hf-deployment

for name in clients.conf sql.conf queries.conf auth.conf accounting.conf
do
    test -f "$STAGE/$name"
done

install -o root -g freerad -m 640 \
    "$STAGE/clients.conf" \
    "$BASE/clients.conf"

install -o root -g freerad -m 640 \
    "$STAGE/sql.conf" \
    "$BASE/mods-available/sql"

install -o root -g freerad -m 640 \
    "$STAGE/queries.conf" \
    "$BASE/mods-config/sql/main/postgresql/queries.conf"

install -o root -g freerad -m 640 \
    "$STAGE/auth.conf" \
    "$BASE/sites-enabled/hf-auth"

install -o root -g freerad -m 640 \
    "$STAGE/accounting.conf" \
    "$BASE/sites-enabled/hf-accounting"

ln -sf ../mods-available/sql "$BASE/mods-enabled/sql"

rm -f "$BASE/sites-enabled/default"
rm -f "$BASE/sites-enabled/inner-tunnel"
rm -f "$BASE/mods-enabled/eap"

echo "PASS: Five deployment files installed"
echo "PASS: SQL module enabled"
echo "PASS: File permissions configured"
