#!/usr/bin/env bash
# Disposable CI-only integration test, with no bot token and no Telegram calls.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true ]]
# Validate the connector in an isolated network namespace using a mock host file.
bash -n official.sh
python3 -m unittest discover -s tests -v
if ! command -v nft >/dev/null; then
    sudo apt-get update -qq
    sudo apt-get install -y nftables
fi
python3 - <<'XRAY'
import base64, json, tempfile
from pathlib import Path
import connect as c
import sys
sys.path.insert(0,"tests")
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
