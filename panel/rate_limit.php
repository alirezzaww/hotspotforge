<?php
declare(strict_types=1);

function hfRateDb(): PDO {
    $path = getenv('HF_RATE_DB_PATH');
    if (!$path) {
        throw new RuntimeException('HF_RATE_DB_PATH is required');
    }

    $db = new PDO('sqlite:' . $path);
    $db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
    $db->exec('PRAGMA busy_timeout = 5000');
    $db->exec(
        'CREATE TABLE IF NOT EXISTS login_attempts (
            client_key TEXT NOT NULL,
            attempted_at INTEGER NOT NULL
        )'
    );
    $db->exec(
        'CREATE INDEX IF NOT EXISTS idx_login_attempts
         ON login_attempts(client_key, attempted_at)'
    );
    return $db;
}

function hfClientKey(string $ip): string {
    $secretFile = getenv('HF_RATE_SECRET_FILE');
    if (!$secretFile || !is_readable($secretFile)) {
        throw new RuntimeException('Rate limit secret is not configured');
    }

    $secret = file_get_contents($secretFile);
    if ($secret === false || strlen($secret) < 32) {
        throw new RuntimeException('Invalid rate limit secret');
    }

    return hash_hmac('sha256', $ip, $secret);
}

function hfRateAllowed(PDO $db, string $key): bool {
    $cutoff = time() - 900;

    $stmt = $db->prepare(
        'SELECT COUNT(*) FROM login_attempts
         WHERE client_key = ? AND attempted_at > ?'
    );
    $stmt->execute([$key, $cutoff]);

    return (int)$stmt->fetchColumn() < 5;
}

function hfRateFailure(PDO $db, string $key): void {
    $stmt = $db->prepare(
        'INSERT INTO login_attempts(client_key, attempted_at)
         VALUES (?, ?)'
    );
    $stmt->execute([$key, time()]);
}
