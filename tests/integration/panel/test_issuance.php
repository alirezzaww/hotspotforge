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

function issue(
    PDO $db,
    string $request,
    string $profile,
    int $quantity
): array {
    $stmt = $db->prepare(
        'SELECT * FROM cafe_panel.issue_live_batch(?,?,?)'
    );

    $stmt->execute([$request, $profile, $quantity]);

    return $stmt->fetchAll();
}

$plans = [
    'CAFE-1H' => 500000000,
    'CAFE-2H' => 700000000,
    'CAFE-3H' => 1500000000
];

$usernames = [];

foreach ($plans as $profile => $quota) {

    $request = bin2hex(random_bytes(16));

    $cards = issue($db, $request, $profile, 2);

    check(count($cards) === 2, "$profile batch created");

    foreach ($cards as $card) {

        check(
            preg_match('/^CF[0-9]{8}$/D', $card['username']) === 1,
            "$profile username format"
        );

        check(
            preg_match(
                '/^[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{8}$/D',
                $card['password']
            ) === 1,
            "$profile password format"
        );

        check(
            $card['profile'] === $profile,
            "$profile correct profile"
        );

        check(
            (int)$card['quota_bytes'] === $quota,
            "$profile correct quota"
        );

        $usernames[] = $card['username'];

        $stmt = $db->prepare(
            'SELECT * FROM cafe_panel.live_list
             WHERE username = ?'
        );

        $stmt->execute([$card['username']]);

        $row = $stmt->fetch();

        check(
            $row !== false,
            "$profile visible in staff panel"
        );

        check(
            (int)$row['enabled'] === 1,
            "$profile voucher enabled"
        );

        check(
            $row['expires_at'] === null,
            "$profile deadline not started"
        );

        check(
            (int)$row['quota_bytes'] === $quota,
            "$profile listing quota correct"
        );
    }

    $repeated = issue($db, $request, $profile, 2);

    check(
        $repeated === $cards,
        "$profile repeated request is idempotent"
    );

    try {
        issue($db, $request, $profile, 3);

        throw new RuntimeException(
            'FAIL: Changed request accepted'
        );

    } catch (PDOException $e) {

        check(
            $e->getCode() === '22023',
            "$profile changed request rejected"
        );
    }
}

check(
    count(array_unique($usernames)) === 6,
    'All six voucher usernames are unique'
);

foreach ([0, 21] as $qty) {

    try {
        issue(
            $db,
            bin2hex(random_bytes(16)),
            'CAFE-1H',
            $qty
        );

        throw new RuntimeException(
            'FAIL: Invalid quantity accepted'
        );

    } catch (PDOException $e) {

        check(
            $e->getCode() === '22023',
            "Invalid quantity $qty rejected"
        );
    }
}

echo "PASS: Real voucher issuance integration" . PHP_EOL;
