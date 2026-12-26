<?php
declare(strict_types=1);

require_once __DIR__ . '/auth.php';
require_once __DIR__ . '/translations.php';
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
        exit(hfTranslate('invalid_request'));
    }

    $password = $_POST['password'] ?? '';

    $clientIp = $_SERVER['REMOTE_ADDR'] ?? '';
    if (!filter_var($clientIp, FILTER_VALIDATE_IP)) {
        http_response_code(400);
        exit(hfTranslate('invalid_request'));
    }

    $db = hfRateDb();
    $clientKey = hfClientKey($clientIp);

    if (!hfRateAllowed($db, $clientKey)) {
        http_response_code(429);
        $error = hfTranslate('rate_limited');
    } elseif (is_string($password) && hfLogin($password)) {
        unset($_SESSION['hf_login_csrf']);
        header('Location: /cafe-pilot.php', true, 303);
        exit;
    } else {
        hfRateFailure($db, $clientKey);
        $error = hfTranslate('invalid_credentials');
    }
}
?>
<!doctype html>
<html lang="<?= hfPanelLanguage() ?>" dir="<?= hfPanelDirection() ?>">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title><?= htmlspecialchars(hfTranslate('login_title'), ENT_QUOTES, 'UTF-8') ?></title>
<link rel="stylesheet" href="/cafe-assets/staff.css">
</head>
<body class="login-page">
<main class="login-card">
<div class="login-logo" aria-hidden="true">HF</div>
<h1><?= htmlspecialchars(hfPanelBrand(), ENT_QUOTES, 'UTF-8') ?></h1>
<p class="login-subtitle"><?= htmlspecialchars(hfTranslate('login_title'), ENT_QUOTES, 'UTF-8') ?></p>
<?php if ($error): ?>
<p class="login-error" role="alert"><?= htmlspecialchars($error, ENT_QUOTES, 'UTF-8') ?></p>
<?php endif; ?>
<form method="post" class="login-form">
<input type="hidden" name="csrf" value="<?= htmlspecialchars($_SESSION['hf_login_csrf'], ENT_QUOTES, 'UTF-8') ?>">
<label for="password"><?= htmlspecialchars(hfTranslate('admin_password'), ENT_QUOTES, 'UTF-8') ?></label>
<input id="password" name="password" type="password" required autocomplete="current-password">
<button type="submit" class="button primary login-submit"><?= htmlspecialchars(hfTranslate('sign_in'), ENT_QUOTES, 'UTF-8') ?></button>
</form>
</main>
</body>
</html>
