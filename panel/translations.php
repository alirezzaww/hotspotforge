<?php

declare(strict_types=1);

require_once __DIR__ . '/settings.php';

function hfTranslate(string $key): string {
    static $translations = [
        'demo_title' => [
            'en' => 'Demo Mode',
            'fa' => 'حالت آزمایشی',
        ],
        'demo_notice' => [
            'en' => 'Local demonstration only. These vouchers do not provide access to a physical Wi-Fi network.',
            'fa' => 'این محیط صرفاً آزمایشی است و کارت‌ها دسترسی به شبکه وای‌فای واقعی ایجاد نمی‌کنند.',
        ],
        'issued_single' => [
            'en' => 'voucher issued',
            'fa' => 'کارت صادر شد',
        ],

        'print_notice' => [
            'en' => 'These vouchers were issued previously. Printing does not verify current validity or router connectivity.',
            'fa' => 'این کارت‌ها قبلاً صادر شده‌اند. چاپ، اعتبار فعلی یا اتصال روتر را تأیید نمی‌کند.',
        ],
        'request_busy' => [
            'en' => 'Another request is in progress.',
            'fa' => 'درخواست دیگری در حال انجام است.',
        ],
        'busy_help' => [
            'en' => 'Wait a few seconds and refresh the page.',
            'fa' => 'چند ثانیه صبر کنید و صفحه را تازه کنید.',
        ],
        'connection_failed' => [
            'en' => 'Database connection unavailable.',
            'fa' => 'ارتباط با دیتابیس برقرار نیست.',
        ],
        'connection_help' => [
            'en' => 'Check the central database service before issuing new vouchers.',
            'fa' => 'سرویس دیتابیس مرکزی باید بررسی شود. فعلاً کارت جدید نسازید؛ کمی بعد صفحه را تازه کنید.',
        ],
        'retry_connection' => [
            'en' => 'Retry connection',
            'fa' => 'بررسی دوباره اتصال',
        ],
        'clock_warning' => [
            'en' => 'Router clock is not ready.',
            'fa' => 'ساعت روتر هنوز آماده نیست.',
        ],
        'clock_help' => [
            'en' => 'Customer login may be unavailable until clock synchronization completes. Do not change voucher expiration manually.',
            'fa' => 'ممکن است ورود مشتری تا همگام شدن ساعت موقتاً متوقف شود. زمان اعتبار کارت را دستی تغییر ندهید.',
        ],
        'wifi_prefix' => [
            'en' => 'Connect to Wi-Fi',
            'fa' => 'به وای‌فای',
        ],
        'wifi_suffix' => [
            'en' => 'and enter the credentials above.',
            'fa' => 'وصل شوید و نام و رمز بالا را وارد کنید.',
        ],
        'step_issue' => [
            'en' => '1 · Select and issue',
            'fa' => '۱ · انتخاب و صدور',
        ],
        'step_delivery' => [
            'en' => '2 · Give to customer',
            'fa' => '۲ · تحویل به مشتری',
        ],
        'print_instruction' => [
            'en' => 'Select Print vouchers to print.',
            'fa' => 'برای چاپ، روی «چاپ کارت‌ها» بزنید.',
        ],
        'network_prefix' => [
            'en' => 'Select network',
            'fa' => 'شبکه',
        ],
        'network_suffix' => [
            'en' => 'and enter the credentials on the login page.',
            'fa' => 'را انتخاب کند و نام و رمز را در صفحه ورود بنویسد.',
        ],
        'search_example' => [
            'en' => 'e.g. SAMPLE-CARD',
            'fa' => 'مثلاً SAMPLE-CARD',
        ],
        'disable_confirm' => [
            'en' => 'Disable this voucher and disconnect the customer?',
            'fa' => 'این کارت مسدود و اتصال مشتری قطع می‌شود. ادامه می‌دهید؟',
        ],
        'javascript_help' => [
            'en' => 'Enable JavaScript for searching and filtering.',
            'fa' => 'برای جست‌وجو و فیلتر، جاوااسکریپت مرورگر را روشن کنید. صدور و چاپ بدون آن هم کار می‌کند.',
        ],
        'login_title' => [
            'en' => 'Administrator login',
            'fa' => 'ورود مدیریت',
        ],
        'admin_password' => [
            'en' => 'Admin password',
            'fa' => 'رمز عبور مدیر',
        ],
        'sign_in' => [
            'en' => 'Sign in',
            'fa' => 'ورود',
        ],
        'invalid_credentials' => [
            'en' => 'Invalid credentials',
            'fa' => 'اطلاعات ورود نامعتبر است.',
        ],
        'rate_limited' => [
            'en' => 'Too many attempts. Please try again later.',
            'fa' => 'تعداد تلاش‌ها بیش از حد مجاز است. کمی بعد دوباره تلاش کنید.',
        ],
        'print_help' => [
            'en' => 'Match the printer paper size to your selection. Use 100% scale and disable print headers and footers.',
            'fa' => 'اندازه کاغذ چاپگر را با انتخاب بالا هماهنگ کنید. برای اندازه واقعی، مقیاس ۱۰۰٪ را انتخاب کنید و سرصفحه و پاصفحه چاپ را خاموش کنید.',
        ],
        'print_ready' => [
            'en' => 'Vouchers available for printing',
            'fa' => 'کارت‌های تأییدشده برای چاپ',
        ],
        'db_connected' => [
            'en' => 'Central database connected',
            'fa' => 'دیتابیس مرکزی متصل است',
        ],
        'db_unavailable' => [
            'en' => 'Database unavailable',
            'fa' => 'دیتابیس در دسترس نیست',
        ],
        'cached_status' => [
            'en' => 'Cached status',
            'fa' => 'اطلاعات ذخیره‌شده',
        ],
        'busy' => [
            'en' => 'Another request is in progress',
            'fa' => 'درخواست دیگری در حال انجام است',
        ],
        'issued_count' => [
            'en' => 'vouchers issued',
            'fa' => 'کارت صادر شده است',
        ],
        'batch_cards' => [
            'en' => 'Current batch',
            'fa' => 'کارت‌های این نوبت',
        ],
        'voucher_rules' => [
            'en' => 'Validity starts at the first successful login. Access ends when time or data runs out. One device at a time.',
            'fa' => 'اعتبار از اولین ورود شروع می‌شود؛ با پایان زمان یا حجم، دسترسی قطع می‌شود. یک دستگاه هم‌زمان.',
        ],
        'unusable' => [
            'en' => 'This voucher cannot be used to log in.',
            'fa' => 'این کارت برای ورود مشتری قابل استفاده نیست.',
        ],
        'no_print_cards' => [
            'en' => 'No vouchers found. Select a voucher from the list.',
            'fa' => 'کارتی برای نمایش پیدا نشد. از فهرست کارت‌ها دوباره انتخاب کنید.',
        ],
        'quota_rules' => [
            'en' => 'Access ends when either time or data runs out. Reconnecting does not extend validity.',
            'fa' => 'زمان یا حجم، هرکدام زودتر تمام شود، دسترسی قطع می‌شود. اتصال دوباره اعتبار را تمدید نمی‌کند.',
        ],
        'after_login' => [
            'en' => 'After first login',
            'fa' => 'پس از اولین ورود',
        ],
        'empty_list' => [
            'en' => 'No vouchers in this section. Create a voucher above.',
            'fa' => 'هنوز کارتی در این بخش نیست. از بالای صفحه یک کارت صادر کنید.',
        ],
        'list_unavailable' => [
            'en' => 'A database connection is required to display vouchers.',
            'fa' => 'برای نمایش کارت‌ها، ارتباط با دیتابیس باید برقرار باشد.',
        ],
        'footer' => [
            'en' => 'Existing voucher validity is preserved. Contact the administrator for technical changes.',
            'fa' => 'اعتبار کارت‌های قبلی حفظ می‌شود. برای تمدید یا تغییر تنظیمات فنی، با مدیر سیستم هماهنگ کنید.',
        ],
        'guest_management' => [
            'en' => 'Guest Wi-Fi management',
            'fa' => 'مدیریت اینترنت مهمان',
        ],
        'navigation' => [
            'en' => 'Main navigation',
            'fa' => 'پیوندهای اصلی',
        ],
        'home' => [
            'en' => 'Home',
            'fa' => 'صفحه اصلی',
        ],
        'advanced' => [
            'en' => 'Advanced management',
            'fa' => 'مدیریت پیشرفته',
        ],
        'technical_settings' => [
            'en' => 'Technical settings for administrators',
            'fa' => 'تنظیمات فنی برای مدیر سیستم',
        ],
        'advanced_disabled' => [
            'en' => 'Advanced management is disabled in this version.',
            'fa' => 'مدیریت پیشرفته در این نسخه غیرفعال است.',
        ],
        'logout' => [
            'en' => 'Sign out',
            'fa' => 'خروج',
        ],
        'preview' => [
            'en' => 'Development preview — database-backed voucher issuance',
            'fa' => 'پنل مرکزی پایلوت — صدور واقعی روی سرور',
        ],
        'guest_voucher' => [
            'en' => 'Guest Wi-Fi voucher',
            'fa' => 'کارت اینترنت مهمان',
        ],
        'verify_voucher' => [
            'en' => 'Verify voucher availability before handing it to the customer.',
            'fa' => 'پیش از تحویل کارت، فعال بودن آن را تأیید کنید.',
        ],
        'paper_size' => [
            'en' => 'Paper size',
            'fa' => 'اندازه کاغذ',
        ],
        'receipt80' => [
            'en' => '80 mm receipt',
            'fa' => 'رسید ۸۰ میلی‌متر',
        ],
        'receipt58' => [
            'en' => '58 mm receipt',
            'fa' => 'رسید ۵۸ میلی‌متر',
        ],
        'business_card' => [
            'en' => '85 × 55 mm business card on A4',
            'fa' => 'کارت ویزیت ۸۵ × ۵۵ روی A4',
        ],
        'a4' => [
            'en' => 'A4 sheet',
            'fa' => 'برگه A4',
        ],
        'print' => [
            'en' => 'Print vouchers',
            'fa' => 'چاپ کارت‌ها',
        ],
        'back' => [
            'en' => 'Back',
            'fa' => 'بازگشت',
        ],
        'intro' => [
            'en' => 'Simple and fast guest Wi-Fi',
            'fa' => 'اینترنت مهمان، ساده و سریع',
        ],
        'issue_customer' => [
            'en' => 'Issue Wi-Fi vouchers for customers.',
            'fa' => 'برای مشتری کارت اینترنت صادر کنید.',
        ],
        'choose_create' => [
            'en' => 'Choose a plan, create a voucher and provide the credentials.',
            'fa' => 'بسته را انتخاب کنید، کارت بسازید و نام کاربری و رمز را به مشتری بدهید.',
        ],
        'refresh' => [
            'en' => 'Refresh',
            'fa' => 'تازه‌سازی',
        ],
        'username' => [
            'en' => 'Username',
            'fa' => 'نام کاربری',
        ],
        'password' => [
            'en' => 'Password',
            'fa' => 'رمز عبور',
        ],
        'copy' => [
            'en' => 'Copy credentials',
            'fa' => 'کپی نام و رمز',
        ],
        'choose_plan' => [
            'en' => 'Choose a plan',
            'fa' => 'چه بسته‌ای می‌خواهید؟',
        ],
        'internet_plan' => [
            'en' => 'Internet plan',
            'fa' => 'بسته اینترنت',
        ],
        'first_login' => [
            'en' => 'From the first successful login',
            'fa' => 'از اولین ورود مشتری',
        ],
        'quantity' => [
            'en' => 'Number of vouchers',
            'fa' => 'تعداد کارت',
        ],
        'quantity_help' => [
            'en' => 'One voucher is enough for one customer.',
            'fa' => 'برای یک مشتری، عدد ۱ کافی است.',
        ],
        'issue' => [
            'en' => 'Issue vouchers',
            'fa' => 'صدور کارت اینترنت',
        ],
        'three_steps' => [
            'en' => 'Three simple steps',
            'fa' => 'فقط همین سه قدم',
        ],
        'create_voucher' => [
            'en' => 'Create a voucher.',
            'fa' => 'کارت را صادر کنید.',
        ],
        'credentials_ready' => [
            'en' => 'The voucher contains the login credentials.',
            'fa' => 'نام کاربری و رمز روی کارت آماده می‌شود.',
        ],
        'print_or_share' => [
            'en' => 'Print or share the credentials.',
            'fa' => 'چاپ کنید یا نام و رمز را بدهید.',
        ],
        'connect_wifi' => [
            'en' => 'Connect to the guest Wi-Fi.',
            'fa' => 'مشتری به وای‌فای وصل شود.',
        ],
        'portal_help' => [
            'en' => 'Login page not opening?',
            'fa' => 'صفحه ورود باز نشد؟',
        ],
        'open_portal' => [
            'en' => 'Open this address in the browser:',
            'fa' => 'مشتری این نشانی را در مرورگر باز کند:',
        ],
        'tracking' => [
            'en' => 'Voucher tracking',
            'fa' => 'پیگیری کارت‌ها',
        ],
        'customer_vouchers' => [
            'en' => 'Customer vouchers',
            'fa' => 'کارت‌های مشتریان',
        ],
        'ready_cards' => [
            'en' => 'Ready vouchers',
            'fa' => 'کارت آماده استفاده',
        ],
        'valid_cards' => [
            'en' => 'Valid vouchers',
            'fa' => 'کارت دارای اعتبار',
        ],
        'search' => [
            'en' => 'Search by username',
            'fa' => 'جست‌وجوی نام کاربری',
        ],
        'filter' => [
            'en' => 'Show',
            'fa' => 'نمایش',
        ],
        'usable_cards' => [
            'en' => 'Usable vouchers',
            'fa' => 'کارت‌های قابل استفاده',
        ],
        'ended_cards' => [
            'en' => 'Expired and disabled',
            'fa' => 'پایان‌یافته و مسدود',
        ],
        'all_cards' => [
            'en' => 'All vouchers',
            'fa' => 'همه کارت‌ها',
        ],
        'plan_quota' => [
            'en' => 'Plan / data allowance',
            'fa' => 'بسته / حجم کل',
        ],
        'status' => [
            'en' => 'Status',
            'fa' => 'وضعیت',
        ],
        'expiry' => [
            'en' => 'Expiration',
            'fa' => 'پایان اعتبار',
        ],
        'management' => [
            'en' => 'Management',
            'fa' => 'مدیریت',
        ],
        'central_management' => [
            'en' => 'Central management',
            'fa' => 'مدیریت مرکزی',
        ],
        'disable' => [
            'en' => 'Disable',
            'fa' => 'مسدود کردن',
        ],
        'plan_1h' => [
            'en' => '1-hour plan',
            'fa' => 'یک‌ساعته',
        ],
        'plan_2h' => [
            'en' => '2-hour plan',
            'fa' => 'دوساعته',
        ],
        'plan_3h' => [
            'en' => '3-hour plan',
            'fa' => 'سه‌ساعته',
        ],
        'duration_1h' => [
            'en' => '1 hour',
            'fa' => '۱ ساعت',
        ],
        'duration_2h' => [
            'en' => '2 hours',
            'fa' => '۲ ساعت',
        ],
        'duration_3h' => [
            'en' => '3 hours',
            'fa' => '۳ ساعت',
        ],
        'quota_500' => [
            'en' => '500 MB',
            'fa' => '۵۰۰ مگابایت',
        ],
        'quota_700' => [
            'en' => '700 MB',
            'fa' => '۷۰۰ مگابایت',
        ],
        'quota_1500' => [
            'en' => '1.5 GB',
            'fa' => '۱٫۵ گیگابایت',
        ],
        'invalid_request' => [
            'en' => 'Invalid request.',
            'fa' => 'درخواست نامعتبر است.',
        ],
        'issue_success' => [
            'en' => 'Vouchers issued successfully. Validity starts at the first successful login.',
            'fa' => 'کارت‌ها صادر شده‌اند و آماده استفاده هستند. اعتبار از اولین ورود موفق آغاز می‌شود.',
        ],
        'operation_failed' => [
            'en' => 'The operation could not be confirmed.',
            'fa' => 'عملیات پنل مرکزی تأیید نشد.',
        ],
        'status_unknown' => [
            'en' => 'Voucher status is unconfirmed',
            'fa' => 'وضعیت کارت تأیید نشده است',
        ],
        'database_status' => [
            'en' => 'Voucher status reflects the latest database records.',
            'fa' => 'وضعیت کارت‌ها براساس آخرین اطلاعات دیتابیس نمایش داده می‌شود.',
        ],
        'database_error' => [
            'en' => 'Unable to verify voucher status. Check the database connection.',
            'fa' => 'وضعیت کارت‌ها قابل تأیید نیست. ارتباط دیتابیس را بررسی کنید.',
        ],
        'ready' => [
            'en' => 'Ready to use',
            'fa' => 'آماده استفاده',
        ],
        'valid' => [
            'en' => 'Valid',
            'fa' => 'دارای اعتبار',
        ],
        'online' => [
            'en' => 'Recently reported connection',
            'fa' => 'گزارش اتصال اخیر',
        ],
        'ended_pending' => [
            'en' => 'Expired; incomplete session',
            'fa' => 'زمان تمام شده؛ نشست ناقص',
        ],
        'ended_time' => [
            'en' => 'Time expired',
            'fa' => 'زمان تمام شده',
        ],
        'ended_quota' => [
            'en' => 'Data allowance exhausted',
            'fa' => 'حجم تمام شده',
        ],
        'disabled' => [
            'en' => 'Disabled',
            'fa' => 'غیرفعال',
        ],
        'review' => [
            'en' => 'Requires review',
            'fa' => 'نیازمند بررسی',
        ],
        'unlimited' => [
            'en' => 'Unlimited data',
            'fa' => 'بدون سقف حجم',
        ],
        'mb' => [
            'en' => 'MB',
            'fa' => 'مگابایت',
        ],
        'gb' => [
            'en' => 'GB',
            'fa' => 'گیگابایت',
        ],
    ];

    if (!isset($translations[$key])) {
        throw new RuntimeException(
            'Unknown translation key: ' . $key
        );
    }

    return $translations[$key][hfPanelLanguage()];
}
