<?php
// cafe central PostgreSQL staff panel.
require_once __DIR__ . '/auth.php';
hfStartSession();
header('Content-Type: text/html; charset=utf-8');
header('Cache-Control: no-store, private');
header('X-Content-Type-Options: nosniff');
header("Content-Security-Policy: default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'");
hfRequireLogin();
require_once __DIR__ . '/settings.php';
require_once __DIR__ . '/translations.php';
function hfPanelTimezone(): string {
    $timezone = getenv('HF_PANEL_TIMEZONE') ?: 'UTC';

    if (!in_array($timezone, DateTimeZone::listIdentifiers(), true)) {
        throw new RuntimeException('Invalid panel timezone');
    }

    return $timezone;
}

date_default_timezone_set(hfPanelTimezone());
$_SESSION['timezone'] = hfPanelTimezone();
function esc($v) { return htmlspecialchars((string)$v, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8'); }
function fa($v) {
    if (hfPanelLanguage() === 'en') {
        return (string)$v;
    }
    return strtr((string)$v, array('0'=>'۰','1'=>'۱','2'=>'۲','3'=>'۳','4'=>'۴','5'=>'۵','6'=>'۶','7'=>'۷','8'=>'۸','9'=>'۹')); }
function latin($v) { return strtr((string)$v, array('۰'=>'0','۱'=>'1','۲'=>'2','۳'=>'3','۴'=>'4','۵'=>'5','۶'=>'6','۷'=>'7','۸'=>'8','۹'=>'9','٠'=>'0','١'=>'1','٢'=>'2','٣'=>'3','٤'=>'4','٥'=>'5','٦'=>'6','٧'=>'7','٨'=>'8','٩'=>'9')); }

function pilotDb(): PDO {
    $host = getenv('HF_DB_HOST') ?: '127.0.0.1';
    $port = getenv('HF_DB_PORT') ?: '5432';
    $name = getenv('HF_DB_NAME') ?: 'hotspotforge';
    $user = getenv('HF_DB_USER') ?: 'hotspotforge_panel';
    $passwordFile = getenv('HF_DB_PASSWORD_FILE');

    if (!$passwordFile || !is_readable($passwordFile)) {
        throw new RuntimeException('Database password file is not configured');
    }

    if (!ctype_digit($port) || (int)$port < 1 || (int)$port > 65535) {
        throw new RuntimeException('Invalid database port');
    }

    $dsn = sprintf(
        'pgsql:host=%s;port=%s;dbname=%s',
        $host,
        $port,
        $name
    );

    return new PDO(
        $dsn,
        $user,
        trim((string)file_get_contents($passwordFile)),
        [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_EMULATE_PREPARES => false,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC
        ]
    );
}

function jump($suffix='') {
    header(
        'Location: /cafe-pilot.php'.$suffix,
        true,
        303
    );
    exit;
}

function statusOf($r,$online) {

    switch ($r['_db_state'] ?? 'review') {

        case 'ready':
            return ['ready',hfTranslate('ready')];

        case 'valid':
            return ['valid',hfTranslate('valid')];

        case 'online':
            return ['online',hfTranslate('online')];

        case 'ended_time':
            return [
                'ended',
                !empty($r['_pending'])
                    ? hfTranslate('ended_pending')
                    : hfTranslate('ended_time')
            ];

        case 'ended_quota':
            return ['ended',hfTranslate('ended_quota')];

        case 'disabled':
            return ['disabled',hfTranslate('disabled')];

        default:
            return ['review',hfTranslate('review')];

    }
}

function dataLabel($bytes) {
    $bytes=(int)$bytes;

    if ($bytes <= 0) {
        return hfTranslate('unlimited');
    }

    if ($bytes < 1000000000) {
        return fa(
            rtrim(rtrim(
                number_format($bytes/1000000,2,'.',''),
                '0'
            ),'.')
        ).' '.hfTranslate('mb');
    }

    return fa(str_replace(
        '.',hfPanelLanguage() === 'fa' ? '٫' : '.',
        rtrim(rtrim(
            number_format($bytes/1000000000,3,'.',''),
            '0'
        ),'.')
    )).' '.hfTranslate('gb');
}

$plans=[
    'CAFE-1H'=>[
        'title'=>hfTranslate('plan_1h'),
        'duration'=>hfTranslate('duration_1h'),
        'data'=>hfTranslate('quota_500'),
        'bytes'=>500000000
    ],
    'CAFE-2H'=>[
        'title'=>hfTranslate('plan_2h'),
        'duration'=>hfTranslate('duration_2h'),
        'data'=>hfTranslate('quota_700'),
        'bytes'=>700000000
    ],
    'CAFE-3H'=>[
        'title'=>hfTranslate('plan_3h'),
        'duration'=>hfTranslate('duration_3h'),
        'data'=>hfTranslate('quota_1500'),
        'bytes'=>1500000000
    ]
];

$_SESSION['cafe_pilot_csrf'] ??=
    bin2hex(random_bytes(32));

$_SESSION['cafe_pilot_batches'] ??= [];
$_SESSION['cafe_pilot_requests'] ??= [];

$error='';
$notice='';
$connected=false;
$cacheUsed=false;
$sessionCards=false;
$gateReady=true;
$timeReady=null;
$onlineKnown=false;
$online=[];
$rows=[];
$cards=[];

$isPost=$_SERVER['REQUEST_METHOD']==='POST';

if ($isPost && (
    !is_string($_POST['csrf'] ?? null) ||
    !hash_equals(
        $_SESSION['cafe_pilot_csrf'],
        $_POST['csrf']
    )
)) {
    http_response_code(403);
    $error=hfTranslate('invalid_request');
    $isPost=false;
}

if ($isPost &&
    ($_POST['action'] ?? '')==='logout') {
    hfLogout();
    jump();
}

$batchId=is_string($_GET['batch'] ?? null)
    ? $_GET['batch'] : '';

$batch=$_SESSION['cafe_pilot_batches']
    [$batchId] ?? null;

$card='';
$showPrint=isset($_GET['print']);
$history=true;

try {

    $db=pilotDb();

    $data=$db->query(
        'SELECT * FROM cafe_panel.live_list
         ORDER BY username'
    )->fetchAll();

    foreach ($data as $r) {

        if (!isset($plans[$r['profile']])) {
            continue;
        }

        $end=$r['expires_at']
            ? new DateTimeImmutable($r['expires_at'])
            : null;

        $deadline = $end
            ? $end->setTimezone(
                new DateTimeZone(hfPanelTimezone())
            )
            : null;

        $rows[]=[
            'name'=>$r['username'],
            'profile'=>$r['profile'],
            'disabled'=>(int)$r['enabled']
                ? 'false' : 'true',
            'limit-bytes-total'=>$r['quota_bytes'],
            'bytes-in'=>$r['used_bytes'],
            'bytes-out'=>0,
            '_deadline'=>$deadline,
            '_db_state'=>$r['state'],
            '_pending'=>(
                (int)$r['open_sessions'] > 0 ||
                (int)$r['open_grants'] > 0
            )
        ];
    }

    $connected=true;
    $onlineKnown=true;

    if ($isPost && !$error) {

        if (($_POST['action'] ?? '')!=='create') {
            throw new RuntimeException(
                'Central operation denied'
            );
        }

        $profile=$_POST['profile'] ?? '';

        $qty=latin(
            is_string($_POST['quantity'] ?? null)
            ? $_POST['quantity'] : ''
        );

        $request=$_POST['request_id'] ?? '';

        if (!is_string($profile) ||
            !isset($plans[$profile]) ||
            !preg_match('/^(?:[1-9]|1[0-9]|20)$/D',$qty) ||
            !is_string($request) ||
            !array_key_exists(
                $request,
                $_SESSION['cafe_pilot_requests']
            )) {
            throw new RuntimeException(
                'Invalid central issuance parameters'
            );
        }

        $existing=$_SESSION[
            'cafe_pilot_requests'
        ][$request];

        // PostgreSQL validates every repeated request.

        $stmt=$db->prepare(
            'SELECT * FROM
             cafe_panel.issue_live_batch(?,?,?)'
        );

        $stmt->execute([$request,$profile,(int)$qty]);

        $generated=$stmt->fetchAll();

        if (count($generated)!==(int)$qty) {
            throw new RuntimeException(
                'Unexpected batch size'
            );
        }

        $newCards=[];

        foreach ($generated as $r) {

            $newCards[]=[
                'name'=>$r['username'],
                'password'=>$r['password'],
                'profile'=>$r['profile'],
                'limit-bytes-total'=>$r['quota_bytes'],
                '_demo'=>false,
                '_status'=>[
                    'ready',
                    hfTranslate('ready')
                ]
            ];
        }

        $newBatch=$existing ?? bin2hex(random_bytes(12));

        $_SESSION['cafe_pilot_requests']
            [$request]=$newBatch;

        $_SESSION['cafe_pilot_batches']
            [$newBatch]=[
                'names'=>array_column($newCards,'name'),
                'cards'=>$newCards,
                'message'=>hfTranslate('issue_success')
            ];

        while (
            count($_SESSION[
                'cafe_pilot_batches'
            ])>15
        ) {
            array_shift($_SESSION[
                'cafe_pilot_batches'
            ]);
        }

        jump('?batch='.urlencode($newBatch));
    }

} catch (Throwable $e) {

    $error=hfTranslate('operation_failed');
    error_log(
        'cafe central panel failure: '.get_class($e)
    );

}

if ($batch && $connected) {

    $currentRows=array_column($rows,null,'name');

    foreach (($batch['cards'] ?? []) as $cardRow) {

        $current=$currentRows[$cardRow['name']] ?? null;

        if (!$current) {
            $cardRow['_status']=[
                'review',
                hfTranslate('status_unknown')
            ];
        } else {
            $cardRow['_status']=statusOf($current,[]);
        }

        $cards[]=$cardRow;
    }

    $batch['message']=hfTranslate('database_status');

} elseif ($batch) {

    $cards=[];
    $error=hfTranslate('database_error');

}

$formId=bin2hex(random_bytes(16));

$_SESSION['cafe_pilot_requests'][$formId]=null;

while (
    count($_SESSION[
        'cafe_pilot_requests'
    ])>50
) {
    array_shift($_SESSION[
        'cafe_pilot_requests'
    ]);
}

session_write_close();

$ready=0; $valid=0; $onlineCount=0;
foreach ($rows as &$r) { $r['_status']=statusOf($r,$online); if ($r['_status'][0]==='ready') $ready++; if(in_array($r['_status'][0],array('valid','online'),true))$valid++; if($r['_status'][0]==='online')$onlineCount++; } unset($r);
$rows=array_reverse($rows);
?>
<!doctype html><html lang="<?= esc(hfPanelLanguage()) ?>" dir="<?= esc(hfPanelDirection()) ?>"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title><?= esc(hfPanelBrand()) ?> | <?= esc(hfTranslate('guest_management')) ?></title><link rel="stylesheet" href="/cafe-assets/staff.css?v=p63-2bfe238497"><?php if ($showPrint): ?><link rel="stylesheet" id="paper-style" href="/cafe-assets/print-receipt80.css?v=20261129"><?php endif; ?><script src="/cafe-assets/staff.js?v=20261129-receipt-final" defer></script></head>
<body<?= $showPrint ? ' class="print-page" data-paper="receipt80"' : '' ?>>
<header class="topbar no-print"><a class="brand" href="/cafe-pilot.php"><span class="brand-icon" aria-hidden="true">H</span><span><bdi dir="ltr"><?= esc(hfPanelBrand()) ?></bdi><small><?= esc(hfTranslate('guest_management')) ?></small></span></a><nav aria-label="<?= esc(hfTranslate('navigation')) ?>"><a href="/cafe-pilot.php"><?= esc(hfTranslate('home')) ?></a><details class="advanced"><summary><?= esc(hfTranslate('advanced')) ?></summary><div><p><?= esc(hfTranslate('technical_settings')) ?></p><span><?= esc(hfTranslate('advanced_disabled')) ?></span></div></details><form method="post"><input type="hidden" name="csrf" value="<?= esc($_SESSION['cafe_pilot_csrf']) ?>"><input type="hidden" name="action" value="logout"><button class="text-button" type="submit"><?= esc(hfTranslate('logout')) ?></button></form></nav></header>
<?php if (hfPanelDemoMode() && !$showPrint): ?>
<div class="demo-banner no-print" role="note">
    <strong><?= esc(hfTranslate('demo_title')) ?></strong>
    <p><?= esc(hfTranslate('demo_notice')) ?></p>
</div>
<?php endif; ?>

<main><div class="alert warning"><?= esc(hfTranslate('preview')) ?></div>
<?php if ($showPrint): ?>
<div class="print-toolbar no-print"><div><h1><?= esc(hfTranslate('guest_voucher')) ?></h1><p><?= esc(hfTranslate('verify_voucher')) ?></p></div><label class="paper-picker" for="paper-size"><?= esc(hfTranslate('paper_size')) ?><select id="paper-size"><option value="receipt80"><?= esc(hfTranslate('receipt80')) ?></option><option value="receipt58"><?= esc(hfTranslate('receipt58')) ?></option><option value="business"><?= esc(hfTranslate('business_card')) ?></option><option value="a4"><?= esc(hfTranslate('a4')) ?></option></select></label><button type="button" class="button primary" data-print><?= esc(hfTranslate('print')) ?></button><a class="button" href="/cafe-pilot.php"><?= esc(hfTranslate('back')) ?></a></div><p class="print-help no-print"><?= esc(hfTranslate('print_help')) ?></p>
<?php else: ?>
<section class="intro"><div><p class="eyebrow"><?= esc(hfTranslate('intro')) ?></p><h1><?= esc(hfTranslate('issue_customer')) ?></h1><p><?= esc(hfTranslate('choose_create')) ?></p></div><span class="connection <?= $connected?'is-online':'is-offline' ?>" role="status"><i aria-hidden="true"></i><?= $sessionCards?hfTranslate('print_ready'):($connected?($cacheUsed?hfTranslate('cached_status'):hfTranslate('db_connected')):(!$gateReady?hfTranslate('busy'):hfTranslate('db_unavailable'))) ?></span></section>
<?php endif; ?>
<?php if ($sessionCards): ?><div class="alert warning no-print" role="status"><?= esc(hfTranslate('print_notice')) ?></div><?php elseif (!$gateReady): ?><div class="alert warning" role="status"><strong><?= esc(hfTranslate('request_busy')) ?></strong><p><?= esc(hfTranslate('busy_help')) ?></p><a href="/cafe-pilot.php" class="button"><?= esc(hfTranslate('refresh')) ?></a></div><?php elseif (!$connected): ?><div class="alert warning" role="alert"><strong><?= esc(hfTranslate('connection_failed')) ?></strong><p><?= esc(hfTranslate('connection_help')) ?></p><a href="/cafe-pilot.php" class="button"><?= esc(hfTranslate('retry_connection')) ?></a></div><?php elseif ($timeReady === false && !$showPrint): ?><div class="alert warning" role="status"><strong><?= esc(hfTranslate('clock_warning')) ?></strong><p><?= esc(hfTranslate('clock_help')) ?></p></div><?php endif; ?>
<?php if ($error): ?><div class="alert danger" role="alert"><?= esc($error) ?></div><?php endif; ?>
<?php if ($notice): ?><div class="alert success" role="status"><?= esc($notice) ?></div><?php endif; ?>
<?php if ($batch && $batch['message']): ?><div class="alert warning" role="alert"><?= esc($batch['message']) ?></div><?php endif; ?>
<?php if ($cards): ?>
<section class="issued" aria-labelledby="issued-title">
<?php if (!$showPrint): ?><div class="section-heading"><div><p class="eyebrow"><?= esc(hfTranslate('batch_cards')) ?></p><h2 id="issued-title"><?= fa(count($cards)) ?> <?= esc(hfTranslate(count($cards) === 1 ? 'issued_single' : 'issued_count')) ?></h2></div><a class="button primary" target="_blank" rel="noopener" href="/cafe-pilot.php?<?= $batch ? 'batch='.urlencode($batchId) : 'card='.urlencode($card) ?>&amp;print=1"><?= esc(hfTranslate('print')) ?></a></div><?php endif; ?>
<div class="voucher-grid"><?php foreach ($cards as $r): $plan=$plans[$r['profile']]; ?><article class="voucher"><div class="voucher-top"><span><bdi dir="ltr"><?= esc(hfPanelBrand()) ?></bdi></span><span><?= $plan['duration'] ?> · <?= esc(dataLabel($r['limit-bytes-total'] ?? 0)) ?></span></div><p class="voucher-caption"><?= esc(hfTranslate('guest_voucher')) ?></p><div class="credential"><span><?= esc(hfTranslate('username')) ?></span><strong dir="ltr"><?= esc($r['name']) ?></strong></div><div class="credential"><span><?= esc(hfTranslate('password')) ?></span><strong dir="ltr"><?= esc($r['password'] ?? '') ?></strong></div><p class="voucher-instruction"><?= esc(hfTranslate('wifi_prefix')) ?> <bdi dir="ltr"><?= esc(hfPanelSSID()) ?></bdi> <?= esc(hfTranslate('wifi_suffix')) ?></p><p class="portal" dir="ltr"><?= esc(hfPanelPortal()) ?></p><p class="fineprint"><?= esc(hfTranslate('voucher_rules')) ?></p><?php if (in_array($r['_status'][0] ?? '', array('disabled','ended','review'), true)): ?><p class="disabled-label"><?= esc($r['_status'][1]) ?> — <?= esc(hfTranslate('unusable')) ?></p><?php endif; ?><button type="button" class="copy-button no-print" data-copy="<?= esc(hfTranslate('username')) ?>: <?= esc($r['name']) ?>&#10;<?= esc(hfTranslate('password')) ?>: <?= esc($r['password'] ?? '') ?>"><?= esc(hfTranslate('copy')) ?></button></article><?php endforeach; ?></div>
</section>
<?php elseif ($showPrint): ?><div class="alert warning"><?= esc(hfTranslate('no_print_cards')) ?></div><?php endif; ?>
<?php if (!$showPrint): ?>
<div class="work-grid"><section class="panel issue-panel" aria-labelledby="issue-title"><div class="step-label"><?= esc(hfTranslate('step_issue')) ?></div><h2 id="issue-title"><?= esc(hfTranslate('choose_plan')) ?></h2><form method="post" id="issue-form"><input type="hidden" name="csrf" value="<?= esc($_SESSION['cafe_pilot_csrf']) ?>"><input type="hidden" name="action" value="create"><input type="hidden" name="request_id" value="<?= esc($formId) ?>"><fieldset class="plan-options" <?= !$connected?'disabled':'' ?>><legend class="sr-only"><?= esc(hfTranslate('internet_plan')) ?></legend><?php foreach($plans as $key=>$plan): ?><label class="plan"><input type="radio" name="profile" value="<?= esc($key) ?>" <?= $key==='CAFE-1H'?'checked':'' ?>><span><span class="plan-title"><?= $plan['title'] ?></span><span class="plan-data"><?= $plan['data'] ?></span><span class="plan-detail"><?= esc(hfTranslate('first_login')) ?></span></span></label><?php endforeach; ?></fieldset><div class="quantity-row"><label for="quantity"><?= esc(hfTranslate('quantity')) ?><small><?= esc(hfTranslate('quantity_help')) ?></small></label><input id="quantity" name="quantity" type="number" min="1" max="20" step="1" value="1" inputmode="numeric" required <?= !$connected?'disabled':'' ?>></div><button type="submit" class="button primary create-button" <?= !$connected?'disabled':'' ?>><?= esc(hfTranslate('issue')) ?></button><p class="form-note"><?= esc(hfTranslate('quota_rules')) ?></p></form></section>
<aside class="panel guide"><div class="step-label"><?= esc(hfTranslate('step_delivery')) ?></div><h2><?= esc(hfTranslate('three_steps')) ?></h2><ol><li><span><?= fa(1) ?></span><div><strong><?= esc(hfTranslate('create_voucher')) ?></strong><p><?= esc(hfTranslate('credentials_ready')) ?></p></div></li><li><span><?= fa(2) ?></span><div><strong><?= esc(hfTranslate('print_or_share')) ?></strong><p><?= esc(hfTranslate('print_instruction')) ?></p></div></li><li><span><?= fa(3) ?></span><div><strong><?= esc(hfTranslate('connect_wifi')) ?></strong><p><?= esc(hfTranslate('network_prefix')) ?> <bdi dir="ltr"><?= esc(hfPanelSSID()) ?></bdi> <?= esc(hfTranslate('network_suffix')) ?></p></div></li></ol><div class="help-note"><strong><?= esc(hfTranslate('portal_help')) ?></strong><p><?= esc(hfTranslate('open_portal')) ?></p><bdi dir="ltr"><?= esc(hfPanelPortal()) ?></bdi></div></aside></div>
<section class="panel list-panel" aria-labelledby="list-title"><div class="section-heading"><div><p class="eyebrow"><?= esc(hfTranslate('tracking')) ?></p><h2 id="list-title"><?= esc(hfTranslate('customer_vouchers')) ?></h2></div><a href="/cafe-pilot.php" class="button secondary"><?= esc(hfTranslate('refresh')) ?></a></div><div class="stats"><div><strong><?= $connected && $onlineKnown?fa($onlineCount):'—' ?></strong><span><?= esc(hfTranslate('online')) ?></span></div><div><strong><?= $connected?fa($ready):'—' ?></strong><span><?= esc(hfTranslate('ready_cards')) ?></span></div><div><strong><?= $connected?fa($valid):'—' ?></strong><span><?= esc(hfTranslate('valid_cards')) ?></span></div></div><div class="filters"><label for="search"><?= esc(hfTranslate('search')) ?><input id="search" type="search" placeholder="<?= esc(hfTranslate('search_example')) ?>" dir="auto" autocomplete="off"></label><label for="filter"><?= esc(hfTranslate('filter')) ?><select id="filter" data-history="<?= $history?'1':'0' ?>"><option value="usable"><?= esc(hfTranslate('usable_cards')) ?></option><option value="online"><?= esc(hfTranslate('online')) ?></option><option value="ended"><?= esc(hfTranslate('ended_cards')) ?></option><option value="all" <?= $history?'selected':'' ?>><?= esc(hfTranslate('all_cards')) ?></option></select></label></div><div class="table-wrap"><table><thead><tr><th><?= esc(hfTranslate('username')) ?></th><th><?= esc(hfTranslate('plan_quota')) ?></th><th><?= esc(hfTranslate('status')) ?></th><th><?= esc(hfTranslate('expiry')) ?></th><th><?= esc(hfTranslate('management')) ?></th></tr></thead><tbody id="voucher-rows"><?php foreach($rows as $r): $state=$r['_status']; $end=$r['_deadline'] ?? null; ?><tr <?= in_array($state[0], array('ready','valid','online'), true) ? '' : 'hidden' ?> data-voucher data-name="<?= esc(strtolower($r['name'])) ?>" data-status="<?= esc($state[0]) ?>"><td class="code" dir="ltr"><?= esc($r['name']) ?></td><td><?= $plans[$r['profile']]['duration'] ?><small><?= esc(dataLabel($r['limit-bytes-total'] ?? 0)) ?></small></td><td><span class="badge <?= esc($state[0]) ?>"><?= esc($state[1]) ?></span></td><td><?= $end?'<bdi dir="ltr">'.esc(fa($end->format('Y/m/d H:i P'))).'</bdi>':hfTranslate('after_login') ?></td><td><div class="row-actions"><span><?= esc(hfTranslate('central_management')) ?></span><?php if(false): ?><form method="post" data-confirm="<?= esc(hfTranslate('disable_confirm')) ?>"><input type="hidden" name="csrf" value="<?= esc($_SESSION['cafe_pilot_csrf']) ?>"><input type="hidden" name="action" value="disable"><input type="hidden" name="name" value="<?= esc($r['name']) ?>"><button type="submit" class="text-button danger-text"><?= esc(hfTranslate('disable')) ?></button></form><?php endif; ?></div></td></tr><?php endforeach; ?></tbody></table></div><p id="empty-list" class="empty-state" <?= count($rows)?'hidden':'' ?>><?= $connected?hfTranslate('empty_list'):hfTranslate('list_unavailable') ?></p><noscript><p><?= esc(hfTranslate('javascript_help')) ?></p></noscript></section>
<footer class="page-footer"><?= esc(hfTranslate('footer')) ?></footer>
<?php endif; ?>
</main><div class="toast" id="toast" role="status" aria-live="polite" hidden></div></body></html>
