<?php

declare(strict_types=1);

define(
    'BASE',
    getenv('HF_TEST_HTTPS') === '1'
        ? 'https' . '://' . 'panel.hotspotforge.test'
        : 'http' . '://' . '127.0.0.1:8080'
);

$cookie = '';

function check(bool $ok, string $label): void {
    if (!$ok) {
        throw new RuntimeException("FAIL: $label");
    }

    echo "PASS: $label\n";
}

function request(
    string $path,
    ?array $data = null
): array {
    global $cookie;

    $headers = [];

    $ch = curl_init(BASE . $path);

    curl_setopt_array($ch, [
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_FOLLOWLOCATION => false,
        CURLOPT_TIMEOUT => 10,
        CURLOPT_PROXY => '',
        CURLOPT_HEADERFUNCTION =>
            function ($ch, $line) use (&$headers) {
                $parts = explode(':', $line, 2);

                if (count($parts) === 2) {
                    $headers[strtolower(trim($parts[0]))][] =
                        trim($parts[1]);
                }

                return strlen($line);
            }
    ]);

    if (getenv('HF_TEST_HTTPS') === '1') {
        curl_setopt_array($ch, [
            CURLOPT_SSL_VERIFYPEER => true,
            CURLOPT_SSL_VERIFYHOST => 2,
            CURLOPT_CAINFO =>
                '/etc/hotspotforge/tls/panel.crt',
            CURLOPT_RESOLVE => [
                'panel.hotspotforge.test:443:127.0.0.1'
            ]
        ]);
    }

    if ($cookie !== '') {
        curl_setopt($ch, CURLOPT_COOKIE, $cookie);
    }

    if ($data !== null) {
        curl_setopt($ch, CURLOPT_POST, true);

        curl_setopt(
            $ch,
            CURLOPT_POSTFIELDS,
            http_build_query($data)
        );
    }

    $body = curl_exec($ch);

    if ($body === false) {
        throw new RuntimeException('HTTP request failed');
    }

    $status = curl_getinfo($ch, CURLINFO_HTTP_CODE);

    curl_close($ch);

    foreach ($headers['set-cookie'] ?? [] as $value) {
        $cookie = explode(';', $value, 2)[0];
    }

    return [
        'status' => $status,
        'body' => $body,
        'headers' => $headers
    ];
}

function field(string $html, string $name): string {
    $dom = new DOMDocument();

    @$dom->loadHTML($html);

    $xpath = new DOMXPath($dom);

    $nodes = $xpath->query(
        '//input[@name="' . $name . '"]'
    );

    if (!$nodes || $nodes->length === 0) {
        throw new RuntimeException(
            "Missing form field: $name"
        );
    }

    return $nodes->item(0)->getAttribute('value');
}

$r = request('/cafe-pilot.php');
$initialHeaders = $r['headers'];

check(
    $r['status'] === 303,
    'Unauthenticated panel access blocked'
);

$r = request('/login.php');

check($r['status'] === 200, 'Login page available');

$csrf = field($r['body'], 'csrf');

check(
    strlen($csrf) === 64,
    'Login CSRF token generated'
);

$cookieHeader = implode(
    '; ',
    $r['headers']['set-cookie'] ?? $initialHeaders['set-cookie'] ?? []
);

check(
    stripos($cookieHeader, 'Secure') !== false,
    'Secure session cookie'
);

check(
    stripos($cookieHeader, 'HttpOnly') !== false,
    'HttpOnly session cookie'
);

check(
    stripos($cookieHeader, 'SameSite=Lax') !== false,
    'SameSite session protection'
);

$oldCookie = $cookie;

$r = request('/login.php', [
    'password' => 'hotspotforge-test-password'
]);

check(
    $r['status'] === 403,
    'Login without CSRF rejected'
);

$r = request('/login.php', [
    'csrf' => $csrf,
    'password' => 'incorrect-test-password'
]);

check(
    str_contains($r['body'], 'Invalid credentials'),
    'Incorrect password rejected'
);

$r = request('/login.php', [
    'csrf' => $csrf,
    'password' => 'hotspotforge-test-password'
]);

check($r['status'] === 303, 'Staff login successful');

check(
    $cookie !== '' && $cookie !== $oldCookie,
    'Session ID regenerated after login'
);

$r = request('/cafe-pilot.php');

check($r['status'] === 200, 'Authenticated panel available');

$csrf = field($r['body'], 'csrf');
$requestId = field($r['body'], 'request_id');

check(
    strlen($requestId) === 32,
    'Voucher request ID generated'
);

$data = [
    'csrf' => $csrf,
    'action' => 'create',
    'request_id' => $requestId,
    'profile' => 'CAFE-1H',
    'quantity' => '1'
];


if (getenv('HF_TEST_DB_OUTAGE') === '1') {
    $r = request('/cafe-pilot.php', $data);

    check(
        $r['status'] === 200,
        'Panel remains available during database failure'
    );

    check(
        !isset($r['headers']['location']),
        'No successful issuance redirect during failure'
    );

    check(
        str_contains(
            $r['body'],
            'عملیات پنل مرکزی تأیید نشد.'
        ),
        'Database failure message displayed'
    );

    echo "PASS: Database failure handled safely" . PHP_EOL;
    exit(0);
}

$invalid = $data;
$invalid['csrf'] = 'invalid';

$r = request('/cafe-pilot.php', $invalid);

check(
    $r['status'] === 403,
    'Voucher creation without valid CSRF blocked'
);

$r = request('/cafe-pilot.php', $data);

check(
    $r['status'] === 303,
    'Voucher created through real web form'
);

$location = $r['headers']['location'][0] ?? '';

check(
    preg_match(
        '~^/cafe-pilot\.php\?batch=[a-f0-9]{24}$~D',
        $location
    ) === 1,
    'Valid batch redirect'
);

$r = request($location);

check(
    $r['status'] === 200,
    'Issued voucher page available'
);

check(
    preg_match('/CF[0-9]{8}/', $r['body']) === 1,
    'Voucher username displayed'
);

$r = request('/cafe-pilot.php', $data);

check(
    $r['status'] === 303 &&
    ($r['headers']['location'][0] ?? '') === $location,
    'Repeated HTTP issuance returns original batch'
);

$r = request($location . '&print=1');

check(
    $r['status'] === 200,
    'Printable voucher page available'
);

check(
    preg_match('/CF[0-9]{8}/', $r['body']) === 1,
    'Printable voucher contains username'
);

if (getenv('HF_TEST_HTTPS') === '1') {
    foreach ([
        '/auth.php',
        '/rate_limit.php',
        '/unknown.php',
        '/.env',
        '/.git/config'
    ] as $blockedPath) {
        $blocked = request($blockedPath);

        check(
            $blocked['status'] === 404,
            'Internal path blocked: ' . $blockedPath
        );
    }

    $asset = request('/cafe-assets/staff.css');

    check(
        $asset['status'] === 200,
        'Allowed static asset available'
    );
}

$r = request('/cafe-pilot.php.pre-db-config.bak');

check(
    $r['status'] === 404,
    'Historical backup not exposed through web server'
);

$r = request('/cafe-pilot.php', [
    'csrf' => $csrf,
    'action' => 'logout'
]);

check($r['status'] === 303, 'Staff logout successful');

$r = request('/cafe-pilot.php');

check(
    $r['status'] === 303,
    'Panel access blocked after logout'
);

echo "PASS: Full web panel HTTP workflow\n";
