#!/bin/sh
set -eu

BASE=/etc/freeradius/3.0
SQL="$BASE/mods-available/sql"
QUERIES="$BASE/mods-config/sql/main/postgresql/queries.conf"

echo "Configuring PostgreSQL driver..."

sed -i -E \
  -e 's/^[[:space:]]*dialect[[:space:]]*=.*/    dialect = "postgresql"/' \
  -e 's/^[[:space:]]*driver[[:space:]]*=.*/    driver = "rlm_sql_postgresql"/' \
  -e 's/^[[:space:]]*radius_db[[:space:]]*=.*/    radius_db = "hotspotforge_radius_test"/' \
  -e 's/^[[:space:]]*acct_table1[[:space:]]*=.*/    acct_table1 = "cafe_accounting.radacct"/' \
  -e 's/^[[:space:]]*acct_table2[[:space:]]*=.*/    acct_table2 = "cafe_accounting.radacct"/' \
  -e 's/^[[:space:]]*authcheck_table[[:space:]]*=.*/    authcheck_table = "cafe_radius.radcheck"/' \
  -e 's/^[[:space:]]*authreply_table[[:space:]]*=.*/    authreply_table = "cafe_radius.radreply"/' \
  -e 's/^[[:space:]]*usergroup_table[[:space:]]*=.*/    usergroup_table = "cafe_radius.radusergroup"/' \
  "$SQL"

sed -i '/^sql[[:space:]]*{/a\
    server = "127.0.0.1"\
    port = 5432\
    login = "hf_radius_test"\
    password = "hf-radius-disposable-test-only"\
    read_groups = no\
    read_profiles = no
' "$SQL"

echo "Enabling Accounting Class..."

sed -i -E \
  '/^[[:space:]]*(column_name|packet_xlat|reply_xlat)[[:space:]]*=/s/=[[:space:]]*#[[:space:]]*/= /' \
  "$QUERIES"

echo "Enabling SQL module..."

ln -sf ../mods-available/sql "$BASE/mods-enabled/sql"

echo "Installing HotspotForge virtual servers..."

rm -f "$BASE/sites-enabled/default"
rm -f "$BASE/sites-enabled/inner-tunnel"
rm -f "$BASE/mods-enabled/eap"

cp /hf-generated/auth.conf "$BASE/sites-enabled/hf-auth"
cp /hf-generated/accounting.conf "$BASE/sites-enabled/hf-accounting"
cp /hf-test/clients.conf "$BASE/clients.conf"

chown root:freerad \
    "$BASE/clients.conf" \
    "$BASE/sites-enabled/hf-auth" \
    "$BASE/sites-enabled/hf-accounting"

chmod 640 \
    "$BASE/clients.conf" \
    "$BASE/sites-enabled/hf-auth" \
    "$BASE/sites-enabled/hf-accounting"

echo "Checking generated files..."

if grep -q '{{' "$BASE"/sites-enabled/hf-*; then
    echo "ERROR: Unresolved template placeholders"
    exit 1
fi

echo "PASS: FreeRADIUS configuration prepared"
