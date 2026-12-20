"""Apply the deployment overlay once to a clean, pinned upstream checkout."""
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def change(path, before, after, count=1):
    text = path.read_text()
    if text.count(before) != count:
        raise ValueError(f"Unexpected source layout: {path} ({before[:25]})")
    path.write_text(text.replace(before, after))


def prepare(root):
    cfg = root/'config.php'
    change(cfg, '<?php', """<?php
$local = json_decode(file_get_contents('/run/mirza/config.json'), true, 512, JSON_THROW_ON_ERROR);
""")
    change(cfg, "'{database_url}'", "'db'")
    for marker, key in [('database_name','database'), ('username_db','database'),
                        ('password_db','password'), ('API_KEY','token'), ('admin_number','admin'),
                        ('domain_name','domain'), ('username_bot','username')]:
        change(cfg, "'{"+marker+"}'", "$local['"+key+"']")
    change(cfg, '?>', 'unset($local);')
    change(cfg, '$request_exec_timeout = null;', '$request_exec_timeout = 60000;')
    change(root/'botapi.php', '$ch = curl_init($url);', """$ch = curl_init($url);
    if ($ch !== false && is_file('/run/mirza/proxy')) {
        curl_setopt($ch, CURLOPT_PROXY, '127.0.0.1:1080');
        curl_setopt($ch, CURLOPT_PROXYTYPE, CURLPROXY_SOCKS5_HOSTNAME);
    }""")
    change(root/'request.php','CURLOPT_SSL_VERIFYPEER, false','CURLOPT_SSL_VERIFYPEER, true')
    func = root/'function.php'
    source = func.read_text()
    fn = source[source.index('function outputlink('):source.index('function deductBalance(')]
    change(func, fn, fn.replace('CURLOPT_SSL_VERIFYHOST, false','CURLOPT_SSL_VERIFYHOST, 2')
                       .replace('CURLOPT_SSL_VERIFYPEER, false','CURLOPT_SSL_VERIFYPEER, true'))
    change(root/'panels/Drivers/XuiSingle.php',"$used_data_3xui['obj']['lastOnline'] / 1000",
           "intdiv((int)$used_data_3xui['obj']['lastOnline'], 1000)")
    change(root/'panel/inc/config.php','<?php',"""<?php
if (PHP_SAPI !== 'cli') require_once __DIR__.'/../../edge.php';""")
    change(root/'panel/inc/auth.php',"return hash_equals($_SESSION['csrf'] ?? '', $token);",
           "return !empty($_SESSION['csrf']) && hash_equals($_SESSION['csrf'], $token);")
    change(root/'panel/inc/auth.php',"if (!hash_equals($_SESSION['csrf'] ?? '', $token)) {",
           "if (empty($_SESSION['csrf']) || !hash_equals($_SESSION['csrf'], $token)) {", count=2)
    cron = root/'cronbot/run.php'
    change(cron, "$cronbotDir . '/.run.lock'", "dirname($cronbotDir) . '/storage/.run.lock'")
    change(cron, "if ($job['job'] === 'lottery')", """if ($job['job'] === 'backupbot') continue;
        if ($job['job'] === 'lottery')""")
    for rel in ['admin.php','cronbot/sendmessage.php','cronbot/gift.php']:
        path = root/rel
        prefix, dest = ('cronbot/', 'storage/') if rel == 'admin.php' else ('', '../storage/')
        pattern = r"""((?:is_file|file_exists|file_get_contents|file_put_contents|unlink|fopen)\s*\(\s*['"])"""+prefix+r"""(users\.json|username\.json|info|gift)(?=['"])"""
        text, count = re.subn(pattern, lambda m:m[1]+dest+'queue-'+m[2],path.read_text())
        if not count:
            raise ValueError(rel)
        path.write_text(text)
    for name in ['hook.php','edge.php']:
        shutil.copyfile(HERE/name,root/name)
    (root/'PATCHED.txt').write_text('Unofficial deployment overlay, changes and source: https://github.com/nonnoqteh/mirzabot-iran\n')


if __name__ == '__main__':
    prepare(Path(sys.argv[1]))
