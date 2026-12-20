<?php
$peer = trim(file_get_contents('/run/mirza/edge'));
$ip = $_SERVER['HTTP_X_MIRZA_IP'] ?? '';
if (!in_array($_SERVER['REMOTE_ADDR'] ?? '', gethostbynamel($peer) ?: [], true)
    || !filter_var($ip, FILTER_VALIDATE_IP)) {
    http_response_code(403);
    exit;
}
$_SERVER['HTTPS'] = 'on';
$_SERVER['REMOTE_ADDR'] = $ip;
