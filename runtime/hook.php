<?php
if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    http_response_code(405);
    exit;
}
require_once __DIR__.'/edge.php';
require_once __DIR__.'/function.php';
$expected = (string) config_get('setting', 'webhook_secret', '');
$received = $_SERVER['HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN'] ?? '';
if (!checktelegramip() || $expected === '' || !hash_equals($expected, $received)) {
    http_response_code(403);
    exit;
}
$_GET['secret'] = $received;
require __DIR__.'/index.php';
