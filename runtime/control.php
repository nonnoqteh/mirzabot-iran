<?php
if (PHP_SAPI !== 'cli') exit(1);
chdir('/var/www/html');
require_once 'function.php';
require_once 'botapi.php';
function ensureOk($ok, $msg) {
    if (!$ok) { fwrite(STDERR, $msg.PHP_EOL); exit(1); }
}
function apiCall($method, $args = []) {
    $resp = telegram($method, $args);
    ensureOk(!empty($resp['ok']), $method.' failed, code '.($resp['error_code'] ?? 'network'));
    return $resp['result'];
}
$cmd = $argv[1] ?? '';
if ($cmd === 'identity') {
    echo apiCall('getMe')['username'];
    exit;
}
if ($cmd === 'init') {
    require 'db/bootstrap.php';
    $missing = array_diff(require 'db/tables.php', $pdo->query('SHOW TABLES')->fetchAll(PDO::FETCH_COLUMN));
    ensureOk(!$missing && config_get('setting','Bot_Status'), 'Incomplete schema');
    $q=$pdo->prepare('SELECT rule FROM admin WHERE id_admin=?');
    $q->execute([$adminnumber]);
    ensureOk($q->fetchColumn()==='administrator','Check admin id');
    if (!config_get('setting','webhook_secret')) config_set('setting','webhook_secret',bin2hex(random_bytes(32)));
    echo "Schema and administrator OK\n";
} elseif ($cmd === 'password') {
    $pw=stream_get_contents(STDIN);
    ensureOk(strlen($pw)>=14 && strlen($pw)<=72,'Use 14–72 bytes');
    $q=$pdo->prepare("UPDATE admin SET password=? WHERE id_admin=? AND rule='administrator'");
    $q->execute([password_hash($pw,PASSWORD_BCRYPT,['cost'=>12]),$adminnumber]);
    ensureOk($q->rowCount()===1,'Admin not found');
} elseif ($cmd === 'publish' || $cmd === 'status') {
    $target="https://$domainhosts/hook.php";
    $info=apiCall('getWebhookInfo');
    if ($cmd==='publish') {
        ensureOk(!$info['url'] || $info['url']===$target || ($argv[2]??'')==='replace','Existing webhook preserved');
        $secret=config_get('setting','webhook_secret');
        ensureOk(!empty($secret),'Initialize database first');
        apiCall('setWebhook',['url'=>$target,'secret_token'=>$secret,'max_connections'=>3]);
        $info=apiCall('getWebhookInfo');
        ensureOk($info['url']===$target,'Webhook not confirmed');
    }
    $cron=json_decode((string)@file_get_contents('storage/cron_status.json'),true);
    $errors=[];
    foreach (($cron['jobs']??[]) as $job=>$entry) if (!empty($entry['error'])) $errors[]=$job;
    echo json_encode(['bot'=>apiCall('getMe')['username'],'webhook'=>$info['url']===$target,
        'pending'=>$info['pending_update_count'],'last_error_time'=>$info['last_error_date']??null,
        'cron_time'=>$cron['dispatcher']??null,'failed_jobs'=>$errors],JSON_PRETTY_PRINT).PHP_EOL;
} else exit(2);
