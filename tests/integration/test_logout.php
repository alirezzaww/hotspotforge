<?php
declare(strict_types=1);

require '/app/auth.php';

ini_set('session.save_path', '/tmp');

hfStartSession();

$_SESSION['hf_authenticated'] = true;

if (!hfAuthenticated()) {
    exit("FAIL: Login state not established\n");
}

hfLogout();

if (session_status() === PHP_SESSION_ACTIVE) {
    exit("FAIL: Session remains active\n");
}

hfStartSession();

if (hfAuthenticated()) {
    exit("FAIL: Authentication survived logout\n");
}

echo "PASS: Logout revoked authentication\n";
