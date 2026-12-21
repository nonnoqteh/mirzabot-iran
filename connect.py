#!/usr/bin/env python3
"""Independent Telegram transport for a native MirzaBot installation."""
import argparse
import fcntl
import getpass
import hashlib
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


def prepare_binary_dir(create=False):
    # The installer uses umask 077 for secrets. DynamicUser needs directory
    # traversal to execute Xray. Never adjust the private credential directory.
    if create:
        BIN.mkdir(mode=0o755, parents=True)
    require(not BIN.is_symlink() and BIN.is_dir() and BIN.stat().st_uid == os.geteuid(),
            'Unexpected Xray binary directory. Check its owner and path.')
    BIN.chmod(0o755)


def install_binary():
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
            write(BIN/'xray', z.read('xray'), 0o755)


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
        link = getpass.getpass('VLESS XHTTP REALITY link' +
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
        r = sp.run([*args,'https://'+API+'/'], stdout=sp.PIPE, text=True)
        if r.returncode == 0 and r.stdout.split()[-1:] in (['200'],['301'],['302']):
            if tunnel or (DATA/'route-owned').exists():
                if not r.stdout.startswith(LOCAL+' '): continue
            print('Telegram HTTPS OK')
            return
    sys.exit('Telegram HTTPS failed. Check Xray, DNS and the link.')


def units():
    write(UNIT/XRAY, b"""[Unit]
Description=Mirza Connect Telegram tunnel
After=network-online.target
Wants=network-online.target
[Service]
DynamicUser=yes
LoadCredential=link.json:/etc/mirza-connect/link.json
ExecStart=/usr/local/lib/mirza-connect/xray run -config %d/link.json
Restart=on-failure
RestartSec=4
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
CapabilityBoundingSet=
[Install]
WantedBy=multi-user.target
""", 0o644)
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
        run('systemctl','restart',XRAY)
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


def consent():
    print('This routes host connections to api.telegram.org through your Xray server.')
    print('It adds a managed /etc/hosts line, a dedicated nftables OUTPUT rule and two systemd units.')
    print('It affects all host applications using system DNS. Other destinations are unchanged.')
    require(input('Type ENABLE to continue: ').strip()=='ENABLE','Cancelled.')


def setup():
    require(not any(p.exists() or p.is_symlink() for p in (CLI,UNIT/XRAY,UNIT/ROUTE,BIN,DATA)),
            'Existing connector detected. Use mirza-connect status, change or official.')
    data=read_link(True)
    if data:
        consent()
        hosts_text(HOSTS.read_text(), True)
        with socket.socket() as sock: sock.bind((LOCAL,PORT))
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
        print('To retry a failed link use mirza-connect change, then mirza-connect official.')
        apply(data)
    official()


def official():
    require(not any(p.exists() or p.is_symlink() for p in
                    (Path('/var/lib/mirza-ir'),Path('/usr/local/bin/mirza'),Path('/root/install.sh'),
                     Path('/root/confmirza'),Path('/var/lib/mysql'))),
            'Existing installation detected. Use the existing mirza command.')
    for port in (80,443,3306):
        with socket.socket() as sock:
            sock.bind(('0.0.0.0',port))
    if (DATA/'route-owned').exists():
        require(has_table(), 'Missing Telegram route. Run mirza-connect change.')
        test(True)
    test()
    print('Official installer:',OFFICIAL)
    print('The upstream script runs as root, can update itself and manages web, database and firewall settings.')
    print('Review the upstream source before continuing. Enter bot credentials only in the upstream installer.')
    require(input('Type INSTALL to start the upstream installer: ').strip()=='INSTALL','Handoff cancelled.')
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


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',nargs='?',default='status',
                        choices=['setup','status','change','disable','official','route-on','route-off'])
    action=parser.parse_args().action
    require(os.geteuid()==0 and ROOT==Path('/opt/mirza-connect'),'Use the root-owned /opt/mirza-connect checkout.')
    os.umask(0o077)
    if action in ('route-on','route-off'):
        return route(action=='route-on')
    with open('/run/mirza-connect.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if action=='setup': return setup()
        if action=='official': return official()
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
