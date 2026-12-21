#!/usr/bin/env python3
"""Independent Telegram transport for a native MirzaBot installation."""
import argparse
import fcntl
import filecmp
import gzip
import hashlib
import io
import zlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import subprocess as sp
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from runtime.proxy import convert

DATA = Path('/etc/mirza-connect')
BIN = Path('/usr/local/lib/mirza-connect')
CLI = Path('/usr/local/bin/mirza-connect')
UNIT = Path('/etc/systemd/system')
HOSTS = Path('/etc/hosts')
API = 'api.telegram.org'
LOCAL = '127.77.0.1'
PORT = 19081
ENTRY = f'{LOCAL} {API} # mirza-connect'
TABLE = 'mirza_connect'
XRAY = 'mirza-connect-xray.service'
ROUTE = 'mirza-connect-route.service'
VERSION = 'v26.11.9'
OFFICIAL = 'https://raw.githubusercontent.com/mahdiMGF2/mirzabot/main/install.sh'
RULES = f"""table ip {TABLE} {{
    chain output {{
        type nat hook output priority -105; policy accept;
        ip daddr {LOCAL} tcp dport 443 counter dnat to {LOCAL}:{PORT}
    }}
}}
"""


def require(ok, msg):
    if not ok:
        raise SystemExit(msg)


def run(*args, **kw):
    return sp.run(args, check=True, **kw)


def write(path, data, mode=0o600):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(data)
        os.fchmod(temp.fileno(), mode)
    os.replace(temp.name, path)


def fetch(url, dest):
    run('curl', '-q', '-fsSL', '--proto', '=https', '--proto-redir', '=https',
        '--max-time', '180', '--retry', '2', '-o', str(dest), url)


# Keep these floors aligned with select_php_target in the upstream installer.
PHP_MIN = {'8.5':'8.5.12', '8.4':'8.4.27'}
SUITES = {'24.04':'noble', '26.04':'resolute'}


def required_packages(series):
    return ('php'+series, 'php'+series+'-cli', 'libapache2-mod-php'+series)


def compatible(packages):
    for series, minimum in PHP_MIN.items():
        versions = [packages.get(key, '') for key in required_packages(series)]
        # Ignore the Debian epoch and revision when comparing PHP runtime versions.
        if all(re.fullmatch(r'(?:\d+:)?'+re.escape(series)+r'\.\d+(?:[-+~].*)?', v)
               and sp.run(['dpkg','--compare-versions',v.split(':')[-1].split('-')[0],
                           'ge',minimum]).returncode == 0 for v in versions):
            return versions[0]
    return None


def local_packages():
    names = [name for series in PHP_MIN for name in required_packages(series)]
    out = sp.run(['apt-cache','policy',*names],env={**os.environ,'LC_ALL':'C'},
                 stdout=sp.PIPE,stderr=sp.DEVNULL,text=True).stdout
    return dict(re.findall(r'^(\S+):\n\s+Installed: [^\n]*\n\s+Candidate: (\S+)',out,re.M))


def read_ppa(blob):
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as index:
        raw = index.read(32*1024*1024+1)
    if len(raw)>32*1024*1024:
        raise ValueError('Package index too large')
    packages={}
    for paragraph in raw.decode('utf-8',errors='replace').split('\n\n'):
        fields=dict(re.findall(r'^(Package|Version): (\S+)',paragraph,re.M))
        if 'Package' in fields and 'Version' in fields:
            packages[fields['Package']]=fields['Version']
    return packages


def php_check():
    release = platform.freedesktop_os_release()
    suite = SUITES.get(release.get('VERSION_ID'))
    arch = run('dpkg','--print-architecture',stdout=sp.PIPE,text=True).stdout.strip()
    require(release.get('ID')=='ubuntu' and suite and arch in ('amd64','arm64'),
            'Use Ubuntu 24.04 LTS (recommended) or 26.04 on amd64 or arm64.')
    print(f'Checking PHP packages for Ubuntu {release["VERSION_ID"]} ({arch})...',flush=True)
    pkgs=local_packages()
    version=compatible(pkgs)
    if version:
        print('Compatible PHP candidate in local APT metadata:',version)
        return
    url=f'https://ppa.launchpadcontent.net/ondrej/php/ubuntu/dists/{suite}/main/binary-{arch}/Packages.gz'
    try:
        # Metadata only. APT and the upstream installer handle signatures and packages.
        blob=run('curl','-q','-fsSL','--proto','=https','--proto-redir','=https',
                 '--retry','1','--max-time','25','--max-filesize','8388608',url,stdout=sp.PIPE).stdout
        version=compatible(read_ppa(blob))
    except (sp.CalledProcessError, EOFError, OSError, ValueError, zlib.error):
        sys.exit('Could not read the PHP index. Check DNS and HTTPS access to '
                 'ppa.launchpadcontent.net, then retry. No connector changes made.')
    if not version:
        sys.exit('No compatible PHP package set found. MirzaBot needs PHP 8.5.12+ or 8.4.27+ '
                 'with CLI and Apache modules. Use a fresh Ubuntu 24.04 LTS host or the Docker edition. '
                 'No connector changes made.')
    print('Compatible PHP packages listed in the Ondrej PPA:',version)


def prepare_binary_dir(create=False):
    # The installer uses umask 077 for secrets. DynamicUser needs directory
    # traversal to execute Xray. Never adjust the private credential directory.
    if create:
        BIN.mkdir(mode=0o755, parents=True)
    require(not BIN.is_symlink() and BIN.is_dir() and BIN.stat().st_uid == os.geteuid(),
            'Unexpected Xray binary directory. Check its owner and path.')
    BIN.chmod(0o755)


def install_binary(destination=None):
    arch = {'x86_64': '64', 'aarch64': 'arm64-v8a'}.get(platform.machine())
    require(arch, 'Xray setup supports amd64 and arm64.')
    url = f'https://github.com/XTLS/Xray-core/releases/download/{VERSION}/Xray-linux-{arch}.zip'
    with tempfile.TemporaryDirectory() as d:
        archive, digest = Path(d)/'x.zip', Path(d)/'digest'
        fetch(url, archive)
        fetch(url+'.dgst', digest)
        hashes = re.findall(r'(?i)\b[0-9a-f]{64}\b', digest.read_text())
        require(hashlib.sha256(archive.read_bytes()).hexdigest() in [h.lower() for h in hashes],
                'Xray SHA-256 verification failed.')
        with zipfile.ZipFile(archive) as z:
            write(destination or BIN/'xray', z.read('xray'), 0o755)


def configuration(link):
    cfg = convert(link)
    peer = cfg['outbounds'][0]['settings']['vnext'][0]
    if peer['address'].lower().rstrip('.') in (API, LOCAL):
        raise ValueError('Recursive destination')
    cfg['inbounds'] = [{'listen': LOCAL, 'port': PORT, 'protocol': 'tunnel',
                        'settings': {'allowedNetwork': 'tcp', 'rewriteAddress': API,
                                     'rewritePort': 443, 'followRedirect': False}}]
    return json.dumps(cfg).encode()


def read_link(direct=False):
    while True:
        link = input('VLESS XHTTP REALITY link [visible on screen]' +
                     (' (Enter for direct access)' if direct else '') + ': ').strip()
        if direct and not link:
            return None
        try:
            return configuration(link)
        except (ValueError, KeyError, TypeError, AttributeError):
            print('Invalid link. Check the transport, UUID and REALITY settings.')


def hosts_text(text, enable):
    lines = text.splitlines(keepends=True)
    lines = [line for line in lines if line.rstrip('\r\n') != ENTRY]
    if enable:
        for line in lines:
            fields = line.partition('#')[0].lower().split()
            require(not fields or (fields[0] != LOCAL and API not in [s.rstrip('.') for s in fields[1:]]),
                    'Existing Telegram or loopback entry in /etc/hosts. No replacement allowed.')
        if lines and not lines[-1].endswith('\n'):
            lines.append('\n')
        lines.append(ENTRY+'\n')
    return ''.join(lines)


def edit_hosts(enable):
    require(not HOSTS.is_symlink() and HOSTS.is_file(), 'Expected a regular /etc/hosts file.')
    with HOSTS.open('r+', encoding='utf-8', newline='') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        old = f.read()
        new = hosts_text(old, enable)
        if old != new:
            if enable and not (DATA/'hosts.before').exists():
                write(DATA/'hosts.before', old.encode())
            f.seek(0)
            f.write(new)
            f.truncate()
            f.flush()
            os.fsync(f.fileno())


def has_table():
    out = run('nft', 'list', 'tables', stdout=sp.PIPE, text=True).stdout
    return 'table ip '+TABLE in out.splitlines()


def route(enable):
    marker = DATA/'route-owned'
    if enable:
        hosts_text(HOSTS.read_text(), True)
        if has_table():
            require(marker.exists(), 'A conflicting nftables table exists.')
            rules = 'delete table ip '+TABLE+'\n'+RULES
        else:
            rules = RULES
        run('nft', '-f', '-', input=rules.encode())
        write(marker, b'1')
        try:
            edit_hosts(True)
        except BaseException:
            route(False)
            raise
    elif marker.exists():
        edit_hosts(False)
        if has_table():
            run('nft', 'delete', 'table', 'ip', TABLE)
        marker.unlink()


def test(tunnel=False, attempts=3):
    args = ['curl','-q','-fsS','--noproxy','*','--max-time','8','-o','/dev/null',
            '-w','%{remote_ip} %{http_code}']
    if tunnel:
        args += ['--connect-to',f'{API}:443:{LOCAL}:{PORT}']
    for i in range(attempts):
        if i: time.sleep(2)
        r = sp.run([*args,'https://'+API+'/'], stdout=sp.PIPE, stderr=sp.PIPE, text=True)
        if r.returncode == 0 and r.stdout.split()[-1:] in (['200'],['301'],['302']):
            if tunnel or (DATA/'route-owned').exists():
                if not r.stdout.startswith(LOCAL+' '): continue
            print('Xray tunnel HTTPS OK' if tunnel else 'Telegram HTTPS OK')
            return
    if r.returncode:
        print(f'Telegram HTTPS failed after {attempts} attempts (curl {r.returncode}).',file=sys.stderr)
    if tunnel:
        sys.exit('Check the link and run: journalctl -u mirza-connect-xray -n 25 --no-pager')
    sys.exit('Check host DNS, time and the Telegram route. Run mirza-connect status after fixing connectivity if a tunnel is installed.')


def units():
    write(UNIT/XRAY, f"""[Unit]
Description=Mirza Connect Telegram tunnel
After=network-online.target
Wants=network-online.target
[Service]
DynamicUser=yes
LoadCredential=link.json:/etc/mirza-connect/link.json
ExecStart={BIN}/xray run -config %d/link.json
Restart=on-failure
RestartSec=4
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
CapabilityBoundingSet=
[Install]
WantedBy=multi-user.target
""".encode(), 0o644)
    write(UNIT/ROUTE, f"""[Unit]
Description=Local Telegram API route for Mirza Connect
After=nftables.service ufw.service {XRAY}
Wants={XRAY}
Before=apache2.service cron.service
[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/bin/python3 -I {ROOT}/connect.py route-on
ExecStop=/usr/bin/python3 -I {ROOT}/connect.py route-off
[Install]
WantedBy=multi-user.target
""".encode(), 0o644)
    run('systemctl','daemon-reload')


def disable():
    run('systemctl','disable','--now',ROUTE)
    route(False)
    run('systemctl','disable','--now',XRAY)
    print('Telegram route disabled. Private configuration retained.' if (DATA/'link.json').is_file()
          else 'Telegram route disabled. Run mirza-connect change to enter the link again.')


def apply(data):
    file = DATA/'link.json'
    old = file.read_bytes() if file.exists() else None
    active = (DATA/'route-owned').exists()
    write(file, data)
    try:
        try:
            run('systemctl','restart',XRAY)
        except sp.CalledProcessError:
            sys.exit('Xray could not start. Run: journalctl -u mirza-connect-xray -n 25 --no-pager')
        test(True)
        run('systemctl','restart',ROUTE)
        test()
        run('systemctl','enable',XRAY,ROUTE)
    except BaseException:
        if old is not None:
            write(file, old)
        else:
            file.unlink(missing_ok=True)
        if active and old is not None:
            run('systemctl','restart',XRAY)
            run('systemctl','restart',ROUTE)
        else:
            disable()
        raise


def confirm(action, keyword, cancelled):
    answer = input(f'{action}? [Y/n] (Enter for yes): ').strip().upper()
    require(answer in ('', 'Y', 'YES', keyword), cancelled)


def consent():
    print('This routes host connections to api.telegram.org through your Xray server.')
    print('It adds a managed /etc/hosts line, a dedicated nftables OUTPUT rule and two systemd units.')
    print('It affects all host applications using system DNS. Other destinations are unchanged.')
    confirm('Enable the Telegram tunnel', 'ENABLE', 'Cancelled.')


def check_bind(address, port):
    try:
        with socket.socket() as sock:
            sock.bind((address,port))
    except OSError as exc:
        sys.exit(f'Cannot bind TCP {address}:{port} ({exc.strerror}). Check ss -lntp. No listener was stopped.')


def setup():
    require(not any(p.exists() or p.is_symlink() for p in (CLI,UNIT/XRAY,UNIT/ROUTE,BIN,DATA)),
            'Existing connector detected. Use mirza-connect status, change or official.')
    php_check()
    data=read_link(True)
    if data:
        consent()
        hosts_text(HOSTS.read_text(), True)
        check_bind(LOCAL, PORT)
        if not shutil.which('nft'):
            run('apt-get','update',umask=0o022)
            run('apt-get','--no-remove','install','-y','nftables',umask=0o022)
        require(not has_table(),'Conflicting nftables table.')
        DATA.mkdir(mode=0o700)
        prepare_binary_dir(create=True)
        try:
            install_binary()
            units()
        except BaseException:
            for path in (UNIT/XRAY,UNIT/ROUTE,BIN/'xray'): path.unlink(missing_ok=True)
            BIN.rmdir()
            DATA.rmdir()
            raise
        write(CLI, b'#!/bin/sh\nexec /usr/bin/python3 -I /opt/mirza-connect/connect.py "$@"\n',0o755)
        print('Testing the Telegram connection...')
        apply(data)
    official()


def official():
    require(not any(p.exists() or p.is_symlink() for p in
                    (Path('/var/lib/mirza-ir'),Path('/usr/local/bin/mirza'),Path('/root/install.sh'),
                     Path('/root/confmirza'),Path('/var/lib/mysql'))),
            'Existing installation detected. Use the existing mirza command.')
    for port in (80,443,3306):
        check_bind('0.0.0.0', port)
    if (DATA/'route-owned').exists():
        require(has_table(), 'Missing Telegram route. Run mirza-connect change.')
        test(True)
    test()
    print('Official installer:',OFFICIAL)
    print('The upstream script runs as root, can update itself and manages web, database and firewall settings.')
    print('Review the upstream source before continuing. Enter bot credentials only in the upstream installer.')
    confirm('Start the official MirzaBot installer', 'INSTALL', 'Handoff cancelled.')
    with tempfile.TemporaryDirectory(dir='/root') as d:
        script=Path(d)/'install.sh'
        fetch(OFFICIAL,script)
        run('bash','-n',str(script))
        print('Downloaded installer SHA-256:',hashlib.sha256(script.read_bytes()).hexdigest(),flush=True)
        os.chdir('/root')
        os.umask(0o022)
        clean=os.environ.copy()
        for key in list(clean):
            if key.lower() in ('http_proxy','https_proxy','all_proxy'):
                del clean[key]
        run('bash',str(script),env=clean)


REPO = 'https://github.com/nonnoqteh/mirzabot-iran.git'


def git(*args):
    return run('git', '-C', str(ROOT), *args, stdout=sp.PIPE, text=True).stdout.strip()


def check_checkout():
    require(not ROOT.is_symlink() and ROOT.stat().st_uid == os.geteuid()
            and not ROOT.stat().st_mode & 0o022 and (ROOT/'.git').is_dir()
            and not (ROOT/'.git').is_symlink(), 'Unexpected checkout permissions.')
    require(git('remote','get-url','origin') == REPO and git('branch','--show-current') == 'main',
            'Expected the original main checkout.')
    require(not git('status','--porcelain','--untracked-files=all'),
            'Save local changes outside the checkout first.')


def update():
    check_checkout()
    git('fetch','origin','main')
    target = git('rev-parse','FETCH_HEAD')
    git('merge-base','--is-ancestor','HEAD',target)
    if git('rev-parse','HEAD') == target:
        print('Connector is current.')
        return
    print('Incoming commit:', target)
    print(git('diff','--stat','HEAD',target))
    require(input('Review the changes. Update connector code? [y/N] ').strip().lower() in ('y','yes'),
            'Cancelled.')
    git('merge','--ff-only',target)
    print('Connector updated. Run mirza-connect update-xray to refresh Xray separately.')


def update_xray():
    prepare_binary_dir()
    binary = BIN/'xray'
    require(binary.is_file() and not binary.is_symlink(), 'Missing or unexpected Xray binary.')
    active = (DATA/'route-owned').exists()
    running = sp.run(['systemctl','is-active','--quiet',XRAY]).returncode == 0
    require(active == running, 'Inconsistent service state. Check mirza-connect status first.')
    print('Target Xray release:', VERSION)
    require(input('Refresh Xray and restart it if active? [y/N] ').strip().lower() in ('y','yes'),
            'Cancelled.')
    with tempfile.TemporaryDirectory(dir=BIN) as d:
        candidate = Path(d)/'xray'
        install_binary(candidate)
        if filecmp.cmp(candidate,binary,shallow=False):
            print('Xray is current.')
            return
        previous = Path(d)/'previous'
        os.link(binary,previous)
        os.replace(candidate,binary)
        try:
            if active:
                run('systemctl','restart',XRAY)
                test(True)
                test()
        except BaseException:
            os.replace(previous,binary)
            print('Previous binary restored. Restarting Xray.')
            run('systemctl','restart',XRAY)
            raise
    print('Xray updated.')


def uninstall():
    check_checkout()
    for folder in (DATA,BIN):
        require(not folder.is_symlink() and folder.is_dir() and folder.stat().st_uid == os.geteuid(),
                'Unexpected connector directory.')
    require(not any(p.is_symlink() for p in (CLI,UNIT/ROUTE,UNIT/XRAY)) and
            str(ROOT/'connect.py') in CLI.read_text() and
            str(ROOT/'connect.py') in (UNIT/ROUTE).read_text() and
            str(BIN/'xray') in (UNIT/XRAY).read_text(), 'Unexpected connector files.')
    require(not git('stash','list') and git('branch','--format=%(refname:short)') == 'main'
            and not git('log','--oneline','origin/main..HEAD'),
            'Preserve local branches, commits and stashes before uninstalling.')
    require(not git('clean','-ndx','-e','__pycache__/'),
            'Move extra files out of the checkout before removal.')
    print('Remove the tunnel, saved link, host snapshot, units, Xray and connector checkout.')
    print('MirzaBot and its database will stay installed. Telegram may become unreachable.')
    require(input('Type REMOVE to uninstall: ').strip() == 'REMOVE','Cancelled.')
    disable()
    require(ENTRY not in HOSTS.read_text().splitlines(), 'Managed hosts entry remains. Check routing.')
    for unit in (ROUTE,XRAY):
        (UNIT/unit).unlink()
    run('systemctl','daemon-reload')
    for path in (BIN/'xray',DATA/'link.json',DATA/'hosts.before',CLI):
        path.unlink(missing_ok=True)
    for folder in (DATA,BIN):
        if not any(folder.iterdir()):
            folder.rmdir()
        else:
            print('Kept extra files in',folder)
    os.chdir('/')
    shutil.rmtree(ROOT)
    print('Mirza Connect removed.')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',nargs='?',default='status',
                        choices=['update','update-xray','uninstall','setup','check','status','change','disable','official','route-on','route-off'])
    action=parser.parse_args().action
    if action=='check': return php_check()
    require(os.geteuid()==0 and ROOT==Path('/opt/mirza-connect'),'Use the root-owned /opt/mirza-connect checkout.')
    os.umask(0o077)
    if action in ('route-on','route-off'):
        return route(action=='route-on')
    with open('/run/mirza-connect.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if action=='update': return update()
        if action=='update-xray': return update_xray()
        if action=='uninstall': return uninstall()
        if action=='setup': return setup()
        if action=='official':
            result = sp.run(['bash',str(ROOT/'official.sh'),'--resume-check'])
            require(result.returncode == 0, 'Upstream installation stopped.')
            php_check()
            return official()
        if action=='change':
            prepare_binary_dir()
            data=read_link()
            if not (DATA/'route-owned').exists(): consent()
            return apply(data)
        if action=='disable':
            require(input('Type DISABLE to return Telegram to direct routing: ').strip()=='DISABLE','Cancelled.')
            return disable()
        run('systemctl','is-active',XRAY,ROUTE)
        require(has_table() and ENTRY in HOSTS.read_text().splitlines(),'Route missing. Run mirza-connect change.')
        test(True)
        test()


if __name__=='__main__':
    try: main()
    except (KeyboardInterrupt,EOFError): sys.exit('Cancelled.')
    except (OSError,sp.SubprocessError,zipfile.BadZipFile) as exc:
        sys.exit(f'Failed: {type(exc).__name__}. Check service status and network connectivity.')
