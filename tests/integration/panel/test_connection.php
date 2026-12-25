<?php

declare(strict_types=1);

$db = new PDO(
    'pgsql:host=127.0.0.1;port=5432;dbname=hotspotforge_panel_test',
    'hf_panel_test',
    'hf-panel-disposable-test-only',
    [
        PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_EMULATE_PREPARES => false,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC
    ]
);

function check(bool $result, string $label): void {
    if (!$result) {
        throw new RuntimeException("FAIL: " . $label);
    }

    echo "PASS: " . $label . PHP_EOL;
}

check(
    $db->query('SELECT current_user')->fetchColumn()
        === 'hf_panel_test',
    'Restricted PostgreSQL connection'
);

$checks = [
    'Panel role membership' =>
        "pg_has_role(current_user, 'cafe_panel_pilot', 'MEMBER')",

    'Panel schema accessible' =>
        "has_schema_privilege(current_user, 'cafe_panel', 'USAGE')",

    'Voucher listing permitted' =>
        "has_table_privilege(current_user, 'cafe_panel.live_list', 'SELECT')",

    'Voucher creation function permitted' =>
        "has_function_privilege(
            current_user,
            'cafe_panel.issue_live_batch(text,text,integer)',
            'EXECUTE'
        )",

    'Direct voucher insertion forbidden' =>
        "NOT has_table_privilege(
            current_user, (
        SELECT c.oid
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'cafe_core'
          AND c.relname = 'vouchers'
    ), 'INSERT'
        )",

    'Direct credential access forbidden' =>
        "NOT has_column_privilege(
            current_user, (
        SELECT c.oid
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'cafe_radius'
          AND c.relname = 'credentials'
    ), 'secret', 'SELECT'
        )",

    'Schema modification forbidden' =>
        "NOT has_schema_privilege(
            current_user, 'cafe_panel', 'CREATE'
        )",

    'No administrator privileges' =>
        "EXISTS (
            SELECT 1 FROM pg_roles
            WHERE rolname = current_user
              AND NOT rolsuper
              AND NOT rolcreatedb
              AND NOT rolcreaterole
              AND NOT rolbypassrls
        )"
];

foreach ($checks as $label => $sql) {
    $result = $db->query(
        "SELECT CASE WHEN ($sql) THEN 1 ELSE 0 END"
    )->fetchColumn();

    check((int)$result === 1, $label);
}

$db->query(
    'SELECT * FROM cafe_panel.live_list LIMIT 1'
)->fetchAll();

echo "PASS: Real voucher listing query" . PHP_EOL;
echo "PASS: Panel database connection integration" . PHP_EOL;
