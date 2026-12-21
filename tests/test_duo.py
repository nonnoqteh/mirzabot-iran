"""Exercise the fresh-host path without root, packages, services or network."""
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parents[1] / 'all.sh').read_text()
LIB = SCRIPT.split('duo() (')[0]


class Duo(unittest.TestCase):
    def test_syntax(self):
        subprocess.run(['bash', '-n'], input=SCRIPT, text=True, check=True)

    def test_domain(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / 'config.php'
            for value, expected in [('bot.example.org/path', 'bot.example.org'),
                                    ('../etc', ''), ('bot.ex;ample.org', ''), ('', '')]:
                cfg.write_text(f"$domainhosts = '{value}';\n")
                r = subprocess.run(['bash', '-c', LIB+'bot_domain "$1"', 'test', str(cfg)],
                                   text=True, capture_output=True)
                self.assertEqual(r.returncode == 0, bool(expected))
                self.assertEqual(r.stdout.strip(), expected)

    def test_ports_and_existing_service(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = LIB.replace('/var/run/docker.sock', tmp+'/socket').replace('/etc/', tmp+'/etc/')
            script += '''
systemctl() { [[ $1 == cat && $scenario == panel ]]; }
ss() {
    [[ $* != *19081* ]] || echo connector
    if [[ $scenario == busy ]]; then echo busy; fi
}
scenario=$1
panel_check
'''
            for case in ('panel', 'busy', 'ready'):
                r = subprocess.run(['bash','-c',script,'test',case],capture_output=True)
                self.assertEqual(r.returncode == 0, case == 'ready')

    def test_tls_gate(self):
        for valid in (True, False):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                live = root/'etc/letsencrypt/live/bot.example.org'
                live.mkdir(parents=True)
                for name in ('fullchain.pem','privkey.pem'):
                    (live/name).write_text('fixture')
                (root/'etc/systemd/system').mkdir(parents=True)
                (root/'etc/x-ui').mkdir()
                binary = root/'usr/local/x-ui/x-ui'
                binary.parent.mkdir(parents=True)
                binary.write_text('#!/bin/bash\nif [[ $1 == cert ]]; then exit 0; fi\n'
                                  'echo "port: 8443"\n' + (f'echo "cert: {live}/fullchain.pem"\necho "key: {live}/privkey.pem"\n' if valid else ''))
                binary.chmod(0o700)
                (root/'sanaei.sh').write_text('test -f "'+tmp+'/etc/systemd/system/x-ui.service.d/00-mirza-gate.conf" || exit 1\n'
                    'printf "XUI_WEB_BASE_PATH=abc\\nXUI_USERNAME=test\\nXUI_ACCESS_URL=http://example.org\\n" > "'+tmp+'/etc/x-ui/install-result.env"')
                script = LIB.replace('/etc/',tmp+'/etc/').replace('/usr/local/x-ui',tmp+'/usr/local/x-ui')
                script += '''
work=$1
state=$1
systemctl() { echo "$*" >> "$work/events"; }
curl() { return 0; }
install_panel bot.example.org
'''
                r = subprocess.run(['bash','-euo','pipefail','-c',script,'test',tmp],capture_output=True)
                self.assertEqual(r.returncode == 0, valid, r.stderr)
                self.assertEqual('start x-ui.service' in (root/'events').read_text(), valid)
                self.assertEqual((root/'etc/systemd/system/x-ui.service.d/00-mirza-gate.conf').exists(), not valid)
