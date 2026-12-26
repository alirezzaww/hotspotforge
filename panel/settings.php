<?php
declare(strict_types=1);

function hfPanelLanguage(): string {
    $language = getenv('HF_PANEL_LANGUAGE') ?: 'en';

    if (!in_array($language, ['en', 'fa'], true)) {
        throw new RuntimeException('Unsupported panel language');
    }

    return $language;
}

function hfPanelDirection(): string {
    return hfPanelLanguage() === 'fa' ? 'rtl' : 'ltr';
}

function hfPanelText(
    string $key,
    string $default,
    int $maxBytes
): string {
    $raw = getenv($key);
    $value = $raw === false ? $default : $raw;

    if (
        trim($value) === '' ||
        strlen($value) > $maxBytes ||
        preg_match('//u', $value) !== 1 ||
        preg_match('/[\x00-\x1F\x7F]/u', $value)
    ) {
        throw new RuntimeException(
            'Invalid panel setting: ' . $key
        );
    }

    return $value;
}

function hfPanelBrand(): string {
    return hfPanelText(
        'HF_PANEL_BRAND',
        'HotspotForge',
        80
    );
}

function hfPanelSSID(): string {
    return hfPanelText(
        'HF_PANEL_SSID',
        'HotspotForge-Guest',
        32
    );
}

function hfPanelPortal(): string {
    $url = hfPanelText(
        'HF_PANEL_PORTAL',
        'https' . '://' . 'login.example.invalid',
        512
    );

    $parts = parse_url($url);

    if (
        !filter_var($url, FILTER_VALIDATE_URL) ||
        $parts === false ||
        ($parts['scheme'] ?? '') !== 'https' ||
        empty($parts['host']) ||
        isset($parts['user']) ||
        isset($parts['pass']) ||
        isset($parts['fragment'])
    ) {
        throw new RuntimeException(
            'Invalid HTTPS portal URL'
        );
    }

    return $url;
}

function hfPanelDemoMode(): bool {
    return getenv('HF_DEMO') === '1';
}
