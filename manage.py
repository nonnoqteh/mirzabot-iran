#!/usr/bin/env python3
"""Installer and maintenance commands for an independent Mirza deployment."""
import argparse
import datetime
import fcntl
import getpass
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess as sp
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
from runtime.proxy import convert

ROOT = Path(__file__).resolve().parent
STATE = Path('/var/lib/mirza-ir')
APP = STATE/'app'
CONFIG = APP/'config.json'
WEB = 'mirza-ir-web'
UNITS = Path('/etc/systemd/system')


def check(ok, text):
    if not ok:
        raise SystemExit(text)


def run(*cmd, capture=False, data=None, timeout=None):
    p=sp.run(cmd,cwd=ROOT,input=data,stdout=sp.PIPE if capture else None,
             check=True,timeout=timeout)
    return p.stdout.decode().strip() if capture else ''


def dc(*args, **kw):
    return run('docker','compose','--env-file',str(STATE/'compose.env'),
               '-f',str(ROOT/'compose.yaml'),*args,**kw)


def control(action,*args,**kw):
    return dc('exec','-T','-u','www-data',WEB,'php','/opt/control.php',action,*args,**kw)


def save(path,content,mode=0o600):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(content.encode())
        os.fchmod(f.fileno(),mode)
    os.replace(f.name,path)


def domain_ok(value):
    return len(value)<=253 and '.' in value and all(
        re.fullmatch('[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',x) for x in value.split('.')) and not value.split('.')[-1].isdigit()


def docker_name(value):
    return bool(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_.-]{0,120}',value))


def render(domain,panel):
    check(domain_ok(domain),'Invalid domain')
    template=(ROOT/'runtime/Caddyfile').read_text()
    block=(ROOT/'runtime/panel.caddy').read_text() if panel else ''
    return template.replace('BOT_DOMAIN',domain).replace('    # PANEL',block)


def load():
    return json.loads(CONFIG.read_text())


def ask_password():
    pw=getpass.getpass('Admin password (14–72 bytes): ')
    check(14<=len(pw.encode())<=72 and pw==getpass.getpass('Repeat: '),'Invalid password or mismatch')
    return pw.encode()


def configure():
    check(not CONFIG.exists(),'Already configured. Run up to resume.')
    check(not any(STATE.glob('*password')),'Partial installation. Preserve existing DB passwords.')
    check(not run('docker','volume','ls','--filter','name=^mirza-ir_db$','-q',capture=True),
          'Existing volume. Restore matching secrets first.')
    host=input('Bot domain (example bot.example.org): ').strip().lower()
    check(domain_ok(host),'Enter only the host name')
    admin=input('Telegram admin numeric ID: ').strip()
    check(re.fullmatch('[1-9][0-9]{3,18}',admin),'Invalid ID')
    token=getpass.getpass('BotFather token: ').strip()
    check(re.fullmatch('[0-9]+:[A-Za-z0-9_-]{20,}',token),'Invalid token format')
    external=input('Use existing Docker Caddy? [y/N] ').strip().lower()=='y'
    if external:
        network=input('Existing Caddy bridge network: ').strip()
        peer=input('Caddy container name: ').strip()
        check(docker_name(network) and docker_name(peer),'Invalid docker name')
        attached=json.loads(run('docker','inspect','--format','{{json .NetworkSettings.Networks}}',peer,capture=True))
        check(network in attached,'Caddy is not attached to this network')
    else:
        network,peer='mirza-ir-edge','edge-server'
        for port in (80,443):
            with socket.socket() as sock:
                sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
                sock.bind(('0.0.0.0',port))
    panel=input('Enable web panel /panel/ ? [y/N] ').strip().lower()=='y'
    registry=input('Docker Hub registry [docker.io]: ').strip() or 'docker.io'
    check(domain_ok(registry),'Registry must be a hostname')
    link=getpass.getpass('VLESS XHTTP REALITY URI (empty for direct Telegram): ').strip()
    try:
        xray=convert(link) if link else None
    except (ValueError,TypeError,KeyError,AttributeError):
        sys.exit('Invalid or unsupported VLESS configuration')
    profiles=[] if external else ['standalone']
    if xray: profiles.append('xray')
    APP.mkdir(exist_ok=True,mode=0o755)
    APP.chmod(0o755)
    # Files behind a root-only parent. Only the app directory is mounted in PHP.
    dbpass=secrets.token_hex(32)
    save(STATE/'compose.env',f'STATE={STATE}\nREGISTRY={registry}\nEDGE_NETWORK={network}\nCOMPOSE_PROFILES={",".join(profiles)}\n')
    save(STATE/'Caddyfile',render(host,panel),0o644)
    save(APP/'edge',peer,0o644)
    if xray:
        save(STATE/'xray.json',json.dumps(xray),0o444)
        save(APP/'proxy','enabled',0o444)
    save(STATE/'root-password',secrets.token_hex(32),0o444)
    save(STATE/'user-password',dbpass,0o444)
    save(CONFIG,json.dumps(dict(domain=host,admin=admin,token=token,username='',
         database='mirza',password=dbpass,external=external,panel=panel)),0o644)


def up():
    settings=load()
    if not settings['external']:
        if not run('docker','network','ls','--filter','name=^mirza-ir-edge$','-q',capture=True):
            run('docker','network','create','mirza-ir-edge')
    dc('config','-q')
    dc('build',WEB)
    dc('up','-d','--wait','--wait-timeout','210')
    for attempt in range(4):
        try:
            username=control('identity',capture=True)
            if re.fullmatch('[A-Za-z0-9_]{3,64}',username): break
        except sp.CalledProcessError:
            pass
        time.sleep(3)
    else:
        sys.exit('Telegram getMe failed. Check Xray, DNS and bot token, then run up.')
    settings['username']=username
    save(CONFIG,json.dumps(settings),0o644)
    print('Bot @'+username)
    control('init')
    marker=STATE/'panel-ready'
    if settings['panel'] and not marker.exists():
        control('password',data=ask_password())
        save(marker,'ok')
    if settings['external']:
        print('Merge this new site into your Caddyfile, validate and reload:')
        print((STATE/'Caddyfile').read_text())
    print('Webhook unchanged. Next: python3 manage.py publish')


def probe():
    host=load()['domain']
    for method,expected in [('GET','405'),('POST','403')]:
        code=run('curl','-sS','--noproxy','*','--max-time','15','-X',method,'-o',
                 '/dev/null','-w','%{http_code}',f'https://{host}/hook.php',capture=True)
        check(code==expected, f'HTTPS {method}: {code}, expected {expected}. Check DNS/Caddy.')
    print('HTTPS and rejection checks passed')


def backup():
    folder=STATE/'backups'
    folder.mkdir(exist_ok=True,mode=0o700)
    out=folder/datetime.datetime.now().strftime('db-%Y%m%d-%H%M%S-%f.sql.gz')
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        tmp=Path(temp)/'dump.gz'
        cmd=['docker','compose','--env-file',str(STATE/'compose.env'),'-f',str(ROOT/'compose.yaml'),
             'exec','-T','db','sh','-ec','export MYSQL_PWD="$(cat /run/user-password)"; exec mariadb-dump -u mirza --single-transaction --quick --hex-blob --skip-lock-tables mirza']
        with tmp.open('wb') as f,sp.Popen(cmd,cwd=ROOT,stdout=sp.PIPE) as p:
            with p.stdout:
                z=sp.run(['gzip','-1'],stdin=p.stdout,stdout=f)
            check(p.wait()==0 and z.returncode==0 and tmp.stat().st_size>100,'SQL dump failed')
        run('gzip','-t',str(tmp))
        tmp.rename(out)
    print('Backup:',out)
    for old in sorted(folder.glob('db-*.sql.gz'))[:-7]:
        if re.fullmatch(r'db-\d{8}-\d{6}-\d{6}\.sql\.gz',old.name):
            old.unlink()
    return out


def verify():
    dump=backup()
    db='restore_'+secrets.token_hex(8)
    base=['exec','-T','db','sh','-ec','export MYSQL_PWD="$(cat /run/root-password)"; exec mariadb -uroot -NB "$@"','sh']
    def sql(text):
        return dc(*base,data=(text+';\n').encode(),capture=True)
    sql('CREATE DATABASE '+db+' CHARACTER SET utf8mb4')
    try:
        with sp.Popen(['gzip','-dc',str(dump)],stdout=sp.PIPE) as p:
            with p.stdout:
                sp.run(['docker','compose','--env-file',str(STATE/'compose.env'),'-f',str(ROOT/'compose.yaml'),
                        *base,db],stdin=p.stdout,stderr=sp.DEVNULL,check=True)
            check(p.wait()==0,'Invalid archive')
        for table in ('admin','config'):
            check(int(sql('SELECT COUNT(*) FROM '+db+'.'+table))>0,'Missing '+table)
        print('Restore test passed')
    finally:
        sql('DROP DATABASE '+db)


def timers():
    check(re.fullmatch('/[a-zA-Z0-9_./-]+',str(ROOT)),'Use a simple absolute path')
    for folder in (ROOT,*ROOT.parents,ROOT/'runtime',ROOT/'manage.py',ROOT/'runtime/proxy.py',ROOT/'compose.yaml'):
        check(folder.stat().st_uid==0 and not folder.stat().st_mode & 0o022,
              f'Use a root-owned, non-writable checkout under /opt: {folder}')
    names=[]
    for job,calendar in [('tick','*-*-* *:*:15'),('backup','*-*-* 04:15:00 Asia/Tehran')]:
        name='mirza-ir-'+job
        names.append(name+'.timer')
        save(UNITS/(name+'.service'),f"""[Unit]
Description=Mirza Iran {job}
After=docker.service
[Service]
Type=oneshot
UMask=0077
ExecStart=/usr/bin/python3 -I {ROOT}/manage.py {job}
TimeoutStartSec=900
Nice=10
""",0o644)
        save(UNITS/(name+'.timer'),f"""[Unit]
Description=Mirza Iran schedule {job}
[Timer]
OnCalendar={calendar}
AccuracySec=1s
Persistent={'yes' if job=='backup' else 'no'}
[Install]
WantedBy=timers.target
""",0o644)
    run('systemctl','daemon-reload')
    run('systemctl','enable','--now',*names)
    run('systemctl','start','mirza-ir-tick.service')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['install','up','publish','status','backup','verify','timers','tick','password','stop','start'])
    parser.add_argument('--replace-webhook',action='store_true')
    args=parser.parse_args()
    action=args.action
    check(os.geteuid()==0,'Run as root')
    os.umask(0o077)
    for key in ('COMPOSE_FILE','COMPOSE_PROJECT_NAME','COMPOSE_PROFILES','EDGE_NETWORK','STATE','REGISTRY'):
        os.environ.pop(key,None)
    run('docker','compose','version')
    STATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    check(not STATE.is_symlink() and STATE.stat().st_uid==0,'Check state directory')
    STATE.chmod(0o700)
    with (STATE/('tick.lock' if action=='tick' else 'ops.lock')).open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if action=='install': configure()
        check(CONFIG.is_file(),'Run install first')
        if action in ('install','up'): up()
        if action=='publish':
            probe()
            control('publish','replace' if args.replace_webhook else 'preserve')
        if action=='status':
            dc('ps')
            control('status')
            print('SQL backups:',len(list((STATE/'backups').glob('db-*.sql.gz'))))
        if action=='password': control('password',data=ask_password())
        if action=='backup': backup()
        if action=='verify': verify()
        if action=='timers': timers()
        if action=='tick':
            dc('exec','-T','-u','www-data',WEB,'php','cronbot/run.php',capture=True)
        if action in ('stop','start'): dc(action)


if __name__=='__main__':
    try: main()
    except (OSError,sp.SubprocessError) as e:
        sys.exit(f'Failed: {type(e).__name__}. Check docker compose, permissions and service logs.')
