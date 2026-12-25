<?php
// cafe central PostgreSQL staff panel.
require_once __DIR__ . '/auth.php';
hfStartSession();
header('Content-Type: text/html; charset=utf-8');
header('Cache-Control: no-store, private');
header('X-Content-Type-Options: nosniff');
header("Content-Security-Policy: default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'");
hfRequireLogin();
date_default_timezone_set('Asia/Tehran');
$_SESSION['timezone'] = 'Asia/Tehran';
function esc($v) { return htmlspecialchars((string)$v, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8'); }
function fa($v) { return strtr((string)$v, array('0'=>'۰','1'=>'۱','2'=>'۲','3'=>'۳','4'=>'۴','5'=>'۵','6'=>'۶','7'=>'۷','8'=>'۸','9'=>'۹')); }
function latin($v) { return strtr((string)$v, array('۰'=>'0','۱'=>'1','۲'=>'2','۳'=>'3','۴'=>'4','۵'=>'5','۶'=>'6','۷'=>'7','۸'=>'8','۹'=>'9','٠'=>'0','١'=>'1','٢'=>'2','٣'=>'3','٤'=>'4','٥'=>'5','٦'=>'6','٧'=>'7','٨'=>'8','٩'=>'9')); }
function deadlineOf($v) {
    foreach (array('!M/d/Y H:i:s'=>'M/d/Y H:i:s', '!Y-m-d H:i:s'=>'Y-m-d H:i:s') as $format=>$check) {
        $dt = DateTimeImmutable::createFromFormat($format, $v, new DateTimeZone('Asia/Tehran'));
        $errors = DateTimeImmutable::getLastErrors();
        if ($dt && (!$errors || ($errors['warning_count']===0 && $errors['error_count']===0)) && strtolower($dt->format($check)) === $v) return $dt;
    }
    return null;
}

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
            return ['ready','آماده استفاده'];

        case 'valid':
            return ['valid','دارای اعتبار'];

        case 'online':
            return ['online','گزارش اتصال اخیر'];

        case 'ended_time':
            return [
                'ended',
                !empty($r['_pending'])
                    ? 'زمان تمام شده؛ نشست ناقص'
                    : 'زمان تمام شده'
            ];

        case 'ended_quota':
            return ['ended','حجم تمام شده'];

        case 'disabled':
            return ['disabled','غیرفعال'];

        default:
            return ['review','نیازمند بررسی'];

    }
}

function dataLabel($bytes) {
    $bytes=(int)$bytes;

    if ($bytes <= 0) {
        return 'بدون سقف حجم';
    }

    if ($bytes < 1000000000) {
        return fa(
            rtrim(rtrim(
                number_format($bytes/1000000,2,'.',''),
                '0'
            ),'.')
        ).' مگابایت';
    }

    return fa(str_replace(
        '.','٫',
        rtrim(rtrim(
            number_format($bytes/1000000000,3,'.',''),
            '0'
        ),'.')
    )).' گیگابایت';
}

$plans=[
    'CAFE-1H'=>[
        'title'=>'یک‌ساعته',
        'duration'=>'۱ ساعت',
        'data'=>'۵۰۰ مگابایت',
        'bytes'=>500000000
    ],
    'CAFE-2H'=>[
        'title'=>'دوساعته',
        'duration'=>'۲ ساعت',
        'data'=>'۷۰۰ مگابایت',
        'bytes'=>700000000
    ],
    'CAFE-3H'=>[
        'title'=>'سه‌ساعته',
        'duration'=>'۳ ساعت',
        'data'=>'۱٫۵ گیگابایت',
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
    $error='درخواست نامعتبر است.';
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

        $comment=$end
            ? strtolower(
                $end->setTimezone(
                    new DateTimeZone('Asia/Tehran')
                )->format('M/d/Y H:i:s')
            )
            : '';

        $rows[]=[
            'name'=>$r['username'],
            'profile'=>$r['profile'],
            'disabled'=>(int)$r['enabled']
                ? 'false' : 'true',
            'limit-bytes-total'=>$r['quota_bytes'],
            'bytes-in'=>$r['used_bytes'],
            'bytes-out'=>0,
            'comment'=>$comment,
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
                    'آماده استفاده'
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
                'message'=>'کارت‌ها صادر شده‌اند و آماده استفاده هستند. اعتبار از اولین ورود موفق آغاز می‌شود.'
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

    $error='عملیات پنل مرکزی تأیید نشد.';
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
                'وضعیت کارت تأیید نشده است'
            ];
        } else {
            $cardRow['_status']=statusOf($current,[]);
        }

        $cards[]=$cardRow;
    }

    $batch['message']='وضعیت کارت‌ها براساس آخرین اطلاعات دیتابیس نمایش داده می‌شود.';

} elseif ($batch) {

    $cards=[];
    $error='وضعیت کارت‌ها قابل تأیید نیست. ارتباط دیتابیس را بررسی کنید.';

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
<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>اینترنت مهمان | کافه cafe</title><link rel="stylesheet" href="/cafe-assets/staff.css?v=p63-2bfe238497"><?php if ($showPrint): ?><link rel="stylesheet" id="paper-style" href="/cafe-assets/print-receipt80.css?v=20261129"><?php endif; ?><script src="/cafe-assets/staff.js?v=20261129-receipt-final" defer></script></head>
<body<?= $showPrint ? ' class="print-page" data-paper="receipt80"' : '' ?>>
<header class="topbar no-print"><a class="brand" href="/cafe-pilot.php"><span class="brand-icon" aria-hidden="true">R</span><span>کافه <bdi dir="ltr">cafe</bdi><small>مدیریت اینترنت مهمان</small></span></a><nav aria-label="پیوندهای اصلی"><a href="/cafe-pilot.php">صفحه اصلی</a><details class="advanced"><summary>مدیریت پیشرفته</summary><div><p>تنظیمات فنی برای مدیر سیستم</p><span>مدیریت پیشرفته در این نسخه غیرفعال است.</span></div></details><form method="post"><input type="hidden" name="csrf" value="<?= esc($_SESSION['cafe_pilot_csrf']) ?>"><input type="hidden" name="action" value="logout"><button class="text-button" type="submit">خروج</button></form></nav></header>
<main><div class="alert warning">پنل مرکزی پایلوت — صدور واقعی روی سرور</div>
<?php if ($showPrint): ?>
<div class="print-toolbar no-print"><div><h1>کارت اینترنت مهمان</h1><p>پیش از تحویل کارت، فعال بودن آن را تأیید کنید.</p></div><label class="paper-picker" for="paper-size">اندازه کاغذ<select id="paper-size"><option value="receipt80">رسید ۸۰ میلی‌متر</option><option value="receipt58">رسید ۵۸ میلی‌متر</option><option value="business">کارت ویزیت ۸۵ × ۵۵ روی A4</option><option value="a4">برگه A4</option></select></label><button type="button" class="button primary" data-print>چاپ کارت‌ها</button><a class="button" href="/cafe-pilot.php">بازگشت</a></div><p class="print-help no-print">اندازه کاغذ چاپگر را با انتخاب بالا هماهنگ کنید. برای اندازه واقعی، مقیاس ۱۰۰٪ را انتخاب کنید و سرصفحه و پاصفحه چاپ را خاموش کنید.</p>
<?php else: ?>
<section class="intro"><div><p class="eyebrow">اینترنت مهمان، ساده و سریع</p><h1>برای مشتری کارت اینترنت صادر کنید.</h1><p>بسته را انتخاب کنید، کارت بسازید و نام کاربری و رمز را به مشتری بدهید.</p></div><span class="connection <?= $connected?'is-online':'is-offline' ?>" role="status"><i aria-hidden="true"></i><?= $sessionCards?'کارت‌های تأییدشده برای چاپ':($connected?($cacheUsed?'وضعیت روتر: حداکثر ۵ ثانیه قبل':'دیتابیس مرکزی متصل است'):(!$gateReady?'روتر مشغول است؛ کمی بعد تازه‌سازی کنید':'دیتابیس در دسترس نیست')) ?></span></section>
<?php endif; ?>
<?php if ($sessionCards): ?><div class="alert warning no-print" role="status">این کارت‌ها هنگام صدور در روتر تأیید شده‌اند. چاپ به اتصال دوباره نیاز ندارد؛ وضعیت فعلی اعتبار و اتصال روتر در این صفحه بررسی نشده است.</div><?php elseif (!$gateReady): ?><div class="alert warning" role="status"><strong>درخواست دیگری در حال انجام است.</strong><p>برای جلوگیری از فشار به روتر، درخواست‌ها به نوبت انجام می‌شوند. چند ثانیه صبر کنید و صفحه را تازه کنید؛ این پیام به معنی قطع اتصال روتر نیست.</p><a href="/cafe-pilot.php" class="button">تازه‌سازی</a></div><?php elseif (!$connected): ?><div class="alert warning" role="alert"><strong>ارتباط با دیتابیس برقرار نیست.</strong><p>سرویس دیتابیس مرکزی باید بررسی شود. فعلاً کارت جدید نسازید؛ کمی بعد صفحه را تازه کنید.</p><a href="/cafe-pilot.php" class="button">بررسی دوباره اتصال</a></div><?php elseif ($timeReady === false && !$showPrint): ?><div class="alert warning" role="status"><strong>ساعت روتر هنوز آماده نیست.</strong><p>ممکن است ورود مشتری تا همگام شدن ساعت موقتاً متوقف شود. زمان اعتبار کارت را دستی تغییر ندهید.</p></div><?php endif; ?>
<?php if ($error): ?><div class="alert danger" role="alert"><?= esc($error) ?></div><?php endif; ?>
<?php if ($notice): ?><div class="alert success" role="status"><?= esc($notice) ?></div><?php endif; ?>
<?php if ($batch && $batch['message']): ?><div class="alert warning" role="alert"><?= esc($batch['message']) ?></div><?php endif; ?>
<?php if ($cards): ?>
<section class="issued" aria-labelledby="issued-title">
<?php if (!$showPrint): ?><div class="section-heading"><div><p class="eyebrow">کارت‌های این نوبت</p><h2 id="issued-title"><?= fa(count($cards)) ?> کارت صادر شده است</h2></div><a class="button primary" target="_blank" rel="noopener" href="/cafe-pilot.php?<?= $batch ? 'batch='.urlencode($batchId) : 'card='.urlencode($card) ?>&amp;print=1">چاپ کارت‌ها</a></div><?php endif; ?>
<div class="voucher-grid"><?php foreach ($cards as $r): $plan=$plans[$r['profile']]; ?><article class="voucher"><div class="voucher-top"><span>کافه <bdi dir="ltr">cafe</bdi></span><span><?= $plan['duration'] ?> · <?= esc(dataLabel($r['limit-bytes-total'] ?? 0)) ?></span></div><p class="voucher-caption">کارت اینترنت مهمان</p><div class="credential"><span>نام کاربری</span><strong dir="ltr"><?= esc($r['name']) ?></strong></div><div class="credential"><span>رمز عبور</span><strong dir="ltr"><?= esc($r['password'] ?? '') ?></strong></div><p class="voucher-instruction">به وای‌فای <bdi dir="ltr">Guest-Net</bdi> وصل شوید و نام و رمز بالا را وارد کنید.</p><p class="portal" dir="ltr">https://login.example.invalid</p><p class="fineprint">اعتبار از اولین ورود شروع می‌شود؛ با پایان زمان یا حجم، دسترسی قطع می‌شود. یک دستگاه هم‌زمان.</p><?php if (in_array($r['_status'][0] ?? '', array('disabled','ended','review'), true)): ?><p class="disabled-label"><?= esc($r['_status'][1]) ?> — این کارت برای ورود مشتری قابل استفاده نیست.</p><?php endif; ?><button type="button" class="copy-button no-print" data-copy="نام کاربری: <?= esc($r['name']) ?>&#10;رمز عبور: <?= esc($r['password'] ?? '') ?>">کپی نام و رمز</button></article><?php endforeach; ?></div>
</section>
<?php elseif ($showPrint): ?><div class="alert warning">کارتی برای نمایش پیدا نشد. از فهرست کارت‌ها دوباره انتخاب کنید.</div><?php endif; ?>
<?php if (!$showPrint): ?>
<div class="work-grid"><section class="panel issue-panel" aria-labelledby="issue-title"><div class="step-label">۱ · انتخاب و صدور</div><h2 id="issue-title">چه بسته‌ای می‌خواهید؟</h2><form method="post" id="issue-form"><input type="hidden" name="csrf" value="<?= esc($_SESSION['cafe_pilot_csrf']) ?>"><input type="hidden" name="action" value="create"><input type="hidden" name="request_id" value="<?= esc($formId) ?>"><fieldset class="plan-options" <?= !$connected?'disabled':'' ?>><legend class="sr-only">بسته اینترنت</legend><?php foreach($plans as $key=>$plan): ?><label class="plan"><input type="radio" name="profile" value="<?= esc($key) ?>" <?= $key==='CAFE-1H'?'checked':'' ?>><span><span class="plan-title"><?= $plan['title'] ?></span><span class="plan-data"><?= $plan['data'] ?></span><span class="plan-detail">از اولین ورود مشتری</span></span></label><?php endforeach; ?></fieldset><div class="quantity-row"><label for="quantity">تعداد کارت<small>برای یک مشتری، عدد ۱ کافی است.</small></label><input id="quantity" name="quantity" type="number" min="1" max="20" step="1" value="1" inputmode="numeric" required <?= !$connected?'disabled':'' ?>></div><button type="submit" class="button primary create-button" <?= !$connected?'disabled':'' ?>>صدور کارت اینترنت</button><p class="form-note">زمان یا حجم، هرکدام زودتر تمام شود، دسترسی قطع می‌شود. اتصال دوباره اعتبار را تمدید نمی‌کند.</p></form></section>
<aside class="panel guide"><div class="step-label">۲ · تحویل به مشتری</div><h2>فقط همین سه قدم</h2><ol><li><span>۱</span><div><strong>کارت را صادر کنید.</strong><p>نام کاربری و رمز روی کارت آماده می‌شود.</p></div></li><li><span>۲</span><div><strong>چاپ کنید یا نام و رمز را بدهید.</strong><p>برای چاپ، روی «چاپ کارت‌ها» بزنید.</p></div></li><li><span>۳</span><div><strong>مشتری به وای‌فای وصل شود.</strong><p>شبکه <bdi dir="ltr">Guest-Net</bdi> را انتخاب کند و نام و رمز را در صفحه ورود بنویسد.</p></div></li></ol><div class="help-note"><strong>صفحه ورود باز نشد؟</strong><p>مشتری این نشانی را در مرورگر باز کند:</p><bdi dir="ltr">https://login.example.invalid</bdi></div></aside></div>
<section class="panel list-panel" aria-labelledby="list-title"><div class="section-heading"><div><p class="eyebrow">پیگیری کارت‌ها</p><h2 id="list-title">کارت‌های مشتریان</h2></div><a href="/cafe-pilot.php" class="button secondary">تازه‌سازی</a></div><div class="stats"><div><strong><?= $connected && $onlineKnown?fa($onlineCount):'—' ?></strong><span>گزارش اتصال اخیر</span></div><div><strong><?= $connected?fa($ready):'—' ?></strong><span>کارت آماده استفاده</span></div><div><strong><?= $connected?fa($valid):'—' ?></strong><span>کارت دارای اعتبار</span></div></div><div class="filters"><label for="search">جست‌وجوی نام کاربری<input id="search" type="search" placeholder="مثلاً SAMPLE-CARD" dir="auto" autocomplete="off"></label><label for="filter">نمایش<select id="filter" data-history="<?= $history?'1':'0' ?>"><option value="usable">کارت‌های قابل استفاده</option><option value="online">گزارش اتصال اخیر</option><option value="ended">پایان‌یافته و مسدود</option><option value="all" <?= $history?'selected':'' ?>>همه کارت‌ها</option></select></label></div><div class="table-wrap"><table><thead><tr><th>نام کاربری</th><th>بسته / حجم کل</th><th>وضعیت</th><th>پایان اعتبار</th><th>مدیریت</th></tr></thead><tbody id="voucher-rows"><?php foreach($rows as $r): $state=$r['_status']; $end=deadlineOf($r['comment'] ?? ''); ?><tr <?= in_array($state[0], array('ready','valid','online'), true) ? '' : 'hidden' ?> data-voucher data-name="<?= esc(strtolower($r['name'])) ?>" data-status="<?= esc($state[0]) ?>"><td class="code" dir="ltr"><?= esc($r['name']) ?></td><td><?= $plans[$r['profile']]['duration'] ?><small><?= esc(dataLabel($r['limit-bytes-total'] ?? 0)) ?></small></td><td><span class="badge <?= esc($state[0]) ?>"><?= esc($state[1]) ?></span></td><td><?= $end?'<bdi dir="ltr">'.esc(fa($end->format('Y/m/d H:i'))).'</bdi>':'پس از اولین ورود' ?></td><td><div class="row-actions"><span>مدیریت مرکزی</span><?php if(false): ?><form method="post" data-confirm="این کارت مسدود و اتصال مشتری قطع می‌شود. ادامه می‌دهید؟"><input type="hidden" name="csrf" value="<?= esc($_SESSION['cafe_pilot_csrf']) ?>"><input type="hidden" name="action" value="disable"><input type="hidden" name="name" value="<?= esc($r['name']) ?>"><button type="submit" class="text-button danger-text">مسدود کردن</button></form><?php endif; ?></div></td></tr><?php endforeach; ?></tbody></table></div><p id="empty-list" class="empty-state" <?= count($rows)?'hidden':'' ?>><?= $connected?'هنوز کارتی در این بخش نیست. از بالای صفحه یک کارت صادر کنید.':'برای نمایش کارت‌ها، ارتباط با دیتابیس باید برقرار باشد.' ?></p><noscript><p>برای جست‌وجو و فیلتر، جاوااسکریپت مرورگر را روشن کنید. صدور و چاپ بدون آن هم کار می‌کند.</p></noscript></section>
<footer class="page-footer">اعتبار کارت‌های قبلی حفظ می‌شود. برای تمدید یا تغییر تنظیمات فنی، با مدیر سیستم هماهنگ کنید.</footer>
<?php endif; ?>
</main><div class="toast" id="toast" role="status" aria-live="polite" hidden></div></body></html>
