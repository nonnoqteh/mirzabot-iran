#!/usr/bin/env bash
# Disposable CI-only integration test, with no bot token and no Telegram calls.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true ]]
# Validate the connector in an isolated network namespace using a mock host file.
bash -n official.sh
python3 -m unittest test_connect -v
if ! command -v nft >/dev/null; then
    sudo apt-get update -qq
    sudo apt-get install -y nftables
fi
python3 - <<'XRAY'
import base64, json, tempfile
from pathlib import Path
import connect as c
from test_connect import sample
with tempfile.TemporaryDirectory() as d:
    c.BIN=Path(d)
    c.install_binary()
    dummy=base64.urlsafe_b64encode(bytes(range(32))).decode().rstrip('=')
    config=c.BIN/'test.json'
    config.write_bytes(c.configuration(sample().replace('test-only',dummy)))
    c.run(str(c.BIN/'xray'),'run','-test','-config',str(config))
XRAY
sudo unshare --net -- bash -eu <<'NET'
ip link set lo up
python3 - <<'PY'
import socket, tempfile
from pathlib import Path
import connect as c
with tempfile.TemporaryDirectory() as d:
    c.DATA=Path(d)
    c.HOSTS=c.DATA/'hosts'
    c.HOSTS.write_text('127.0.0.1 localhost\n')
    with socket.socket() as web, socket.socket() as tunnel:
        web.bind(('0.0.0.0',443))
        web.listen()
        tunnel.bind((c.LOCAL,c.PORT))
        tunnel.listen()
        tunnel.settimeout(3)
        c.route(True)
        with socket.create_connection((c.LOCAL,443),3) as client:
            conn,_=tunnel.accept()
            conn.close()
        c.route(False)
        assert not c.has_table()
        assert c.HOSTS.read_text()=='127.0.0.1 localhost\n'
        web.settimeout(3)
        with socket.create_connection((c.LOCAL,443),3) as client:
            conn,_=web.accept()
            conn.close()
PY
NET

export REGISTRY=docker.io EDGE_NETWORK=ci-mirza-edge STATE
STATE=$(mktemp -d)
mkdir "$STATE/app"
openssl rand -hex 32 | tr -d '\n' > "$STATE/root-password"
openssl rand -hex 32 | tr -d '\n' > "$STATE/user-password"
printf 'edge-server' > "$STATE/app/edge"
printf '{"username":"test_bot","database":"mirza","password":"%s","admin":"123456","token":"","domain":"bot.example.org"}' "$(cat "$STATE/user-password")" > "$STATE/app/config.json"
chmod 444 "$STATE"/*password "$STATE"/app/*
docker network create "$EDGE_NETWORK"
trap 'docker compose down --volumes; docker network rm "$EDGE_NETWORK"; rm -rf "$STATE"' EXIT
docker compose --profile standalone --profile xray config -q
docker compose build mirza-ir-web
docker compose up -d --wait --wait-timeout 180 db mirza-ir-web
web() { docker compose exec -T -u www-data mirza-ir-web "$@"; }
web php /opt/control.php init
web php /opt/control.php init
web php -r 'exit(is_writable("storage") ? 0 : 1);'
web sh -ec 'for f in index.php admin.php edge.php hook.php config.php request.php botapi.php function.php cronbot/run.php panel/inc/*.php panels/Drivers/XuiSingle.php; do php -l "$f"; done'
for mode in True False; do
    python3 -c "import manage;print(manage.render('bot.example.org',$mode))" > "$STATE/Caddyfile"
    docker run --rm -v "$STATE/Caddyfile:/etc/caddy/Caddyfile:ro" caddy:2-alpine caddy validate --config /etc/caddy/Caddyfile
done

# Exercise a real image/volume switch and both recovery paths without Telegram.
printf 'STATE=%s\nREGISTRY=docker.io\nEDGE_NETWORK=%s\nCOMPOSE_PROFILES=standalone\n' "$STATE" "$EDGE_NETWORK" > "$STATE/compose.env"
printf ':80 {\n respond "test" 200\n}\n' > "$STATE/Caddyfile"
docker compose --env-file "$STATE/compose.env" up -d --wait edge-server
python3 -m unittest test_quick -v
bash -n install.sh
python3 - <<'PY'
import os
from pathlib import Path
from unittest.mock import patch
import manage as m
m.STATE=Path(os.environ['STATE'])
m.APP=m.STATE/'app'
m.CONFIG=m.APP/'config.json'
cfg=m.load()
cfg['external']=False
m.save(m.CONFIG,m.json.dumps(cfg),0o644)
ref=m.current_ref()
real_control=m.control
def controller(action,*args,**kwargs):
    if action=='identity': return 'test_bot'
    return real_control(action,*args,**kwargs)
with patch.object(m,'control',side_effect=controller), patch.object(m,'probe'):
    m.dc('exec','-T','-u','www-data',m.WEB,'touch','storage/recovery-marker')
    first=m.volume('db','/var/lib/mysql')
    m.deploy(ref,'mirza-ir-web:0.1')
    second=m.volume('db','/var/lib/mysql')
    assert first!=second
    m.dc('exec','-T',m.WEB,'test','-f','storage/recovery-marker')
    m.verify()
    with patch.object(m,'load_snapshot',side_effect=SystemExit('forced migration failure')):
        try: m.deploy(ref,'mirza-ir-web:0.1')
        except SystemExit as exc: assert str(exc)=='forced migration failure'
        else: raise AssertionError('Rollback not exercised')
    assert m.volume('db','/var/lib/mysql')==second
    assert not (m.STATE/'pending-update').exists()
    m.verify()
    oldest=sorted((m.STATE/'snapshots').iterdir())[0]
    with patch('builtins.input',side_effect=[oldest.name,'RESTORE']): m.restore()
    m.verify()
    m.dc('down','--volumes')
PY
