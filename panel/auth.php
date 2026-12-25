<?php
declare(strict_types=1);

function hfStartSession(): void {
    if (session_status() === PHP_SESSION_ACTIVE) {
        return;
    }

    ini_set('session.use_strict_mode', '1');
    ini_set('session.cookie_httponly', '1');
    ini_set('session.cookie_secure', '1');
    ini_set('session.cookie_samesite', 'Lax');

    session_start();
}

function hfAuthenticated(): bool {
    hfStartSession();
    return ($_SESSION['hf_authenticated'] ?? false) === true;
}

function hfRequireLogin(): void {
    if (!hfAuthenticated()) {
        header('Location: /login.php', true, 303);
        exit;
    }
}

function hfLogin(string $password): bool {
    hfStartSession();

    $hashFile = getenv('HF_ADMIN_PASSWORD_HASH_FILE');
    if (!$hashFile || !is_readable($hashFile)) {
        return false;
    }

    $hash = trim((string) file_get_contents($hashFile));

    if (!password_verify($password, $hash)) {
        return false;
    }

    session_regenerate_id(true);
    $_SESSION['hf_authenticated'] = true;
    return true;
}

function hfLogout(): void {
    hfStartSession();

    $_SESSION = [];

    if (ini_get('session.use_cookies')) {
        $params = session_get_cookie_params();

        setcookie(session_name(), '', [
            'expires' => time() - 3600,
            'path' => $params['path'],
            'domain' => $params['domain'],
            'secure' => $params['secure'],
            'httponly' => $params['httponly'],
            'samesite' => $params['samesite'] ?? 'Lax',
        ]);
    }

    session_destroy();
}
