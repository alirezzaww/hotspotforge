<?php
declare(strict_types=1);

require_once __DIR__ . '/auth.php';
require_once __DIR__ . '/rate_limit.php';

hfStartSession();

header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

if (hfAuthenticated()) {
    header('Location: /cafe-pilot.php', true, 303);
    exit;
}

if (!isset($_SESSION['hf_login_csrf'])) {
    $_SESSION['hf_login_csrf'] = bin2hex(random_bytes(32));
}

$error = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $csrf = $_POST['csrf'] ?? '';

    if (!is_string($csrf) ||
        !hash_equals($_SESSION['hf_login_csrf'], $csrf)) {
        http_response_code(403);
        exit('Invalid request');
    }

    $password = $_POST['password'] ?? '';

    $clientIp = $_SERVER['REMOTE_ADDR'] ?? '';
    if (!filter_var($clientIp, FILTER_VALIDATE_IP)) {
        http_response_code(400);
        exit('Invalid request');
    }

    $db = hfRateDb();
    $clientKey = hfClientKey($clientIp);

    if (!hfRateAllowed($db, $clientKey)) {
        http_response_code(429);
        $error = 'Too many attempts. Please try again later.';
    } elseif (is_string($password) && hfLogin($password)) {
        unset($_SESSION['hf_login_csrf']);
        header('Location: /cafe-pilot.php', true, 303);
        exit;
    } else {
        hfRateFailure($db, $clientKey);
        $error = 'Invalid credentials';
    }
}
?>
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>HotspotForge Login</title>
</head>
<body>
<main>
<h1>HotspotForge</h1>
<?php if ($error): ?>
<p role="alert"><?= htmlspecialchars($error, ENT_QUOTES, 'UTF-8') ?></p>
<?php endif; ?>
<form method="post">
<input type="hidden" name="csrf" value="<?= htmlspecialchars($_SESSION['hf_login_csrf'], ENT_QUOTES, 'UTF-8') ?>">
<label for="password">Admin password</label>
<input id="password" name="password" type="password" required autocomplete="current-password">
<button type="submit">Sign in</button>
</form>
</main>
</body>
</html>
