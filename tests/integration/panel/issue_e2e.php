<?php

declare(strict_types=1);

$db = new PDO(
    'pgsql:host=127.0.0.1;port=5432;dbname=hotspotforge_radius_test',
    'hf_panel_test',
    'hf-panel-disposable-test-only',
    [
        PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        PDO::ATTR_EMULATE_PREPARES => false,
        PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC
    ]
);

$stmt = $db->prepare(
    'SELECT * FROM cafe_panel.issue_live_batch(?,?,?)'
);

$stmt->execute([
    bin2hex(random_bytes(16)),
    'CAFE-1H',
    1
]);

$cards = $stmt->fetchAll();

if (count($cards) !== 1) {
    throw new RuntimeException('Unexpected voucher count');
}

$card = $cards[0];

if (
    !preg_match('/^CF[0-9]{8}$/D', $card['username']) ||
    !preg_match('/^[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{8}$/D', $card['password']) ||
    $card['profile'] !== 'CAFE-1H' ||
    (int)$card['quota_bytes'] !== 500000000
) {
    throw new RuntimeException('Invalid generated voucher');
}

echo $card['username'] . ' ' . $card['password'] . PHP_EOL;
