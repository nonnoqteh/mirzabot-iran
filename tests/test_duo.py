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

    def test_custom_domain(self):
        script = LIB + """
timeout() { [[ $4 != missing.example.com ]]; }
panel_domain Bot.example.com
"""
        for bad in ('BOT.example.COM', 'https://p.test', 'p.test:443', 'p.test/path',
                    '-p.test', 'p-.test', 'a'*64+'.test', 'missing.example.com', ''):
            r = subprocess.run(['bash','-eu','-c',script],input=bad+'\nAdmin.Example.net\n',
                               capture_output=True, text=True, check=True)
            self.assertEqual(r.stdout.strip(), 'admin.example.net')

    def test_port_choice(self):
        script = LIB + """
ss() { if [[ $3 == 'sport = :8443' && $1 == -H ]]; then echo busy; fi; }
panel_port
"""
        for value in ('', '22', '80', '443', '2096', '3306', '19081', '65536', '1+1', '-1', '0001', '0'):
            r = subprocess.run(['bash','-eu','-c',script],input=value+'\n9443\n',
                               capture_output=True, text=True, check=True)
            self.assertEqual(r.stdout.strip(), '9443')
        self.assertEqual(subprocess.check_output(['bash','-c',LIB+'ss() { :; }; panel_port'],
                                                 input='\n', text=True).strip(), '8443')

    def test_certificate_scope(self):
        script = LIB + """
certbot() { if [[ $1 == plugins ]]; then echo '* apache'; else echo "$*"; fi; }
systemctl() { :; }
apt-get() { exit 2; }
panel_certificate bot.example.org "$1"
"""
        for name in ('BOT.example.org','admin.example.net'):
            r = subprocess.run(['bash','-euo','pipefail','-c',script,'test',name],
                               text=True,capture_output=True)
            self.assertEqual(r.returncode == 0, name == 'admin.example.net')
            if not r.returncode:
                self.assertIn('--cert-name admin.example.net -d admin.example.net',r.stdout)
                self.assertNotIn('bot.example.org',r.stdout)

    def test_tls_gate(self):
        for valid in (True, False):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                live = root/'etc/letsencrypt/live/panel.example.org'
                live.mkdir(parents=True)
                for name in ('fullchain.pem','privkey.pem'):
                    (live/name).write_text('fixture')
                (root/'etc/systemd/system').mkdir(parents=True)
                (root/'etc/x-ui').mkdir()
                binary = root/'usr/local/x-ui/x-ui'
                binary.parent.mkdir(parents=True)
                binary.write_text('#!/bin/bash\nif [[ $1 == cert ]]; then exit 0; fi\n'
                                  'echo "port: 9443"\n' + (f'echo "cert: {live}/fullchain.pem"\necho "key: {live}/privkey.pem"\n' if valid else ''))
                binary.chmod(0o700)
                (root/'sanaei.sh').write_text('test "$XUI_PANEL_PORT" = 9443 || exit 1\ntest -f "'+tmp+'/etc/systemd/system/x-ui.service.d/00-mirza-gate.conf" || exit 1\n'
                    'printf "XUI_WEB_BASE_PATH=abc\\nXUI_USERNAME=test\\nXUI_ACCESS_URL=http://example.org\\n" > "'+tmp+'/etc/x-ui/install-result.env"')
                script = LIB.replace('/etc/',tmp+'/etc/').replace('/usr/local/x-ui',tmp+'/usr/local/x-ui')
                script += '''
work=$1
state=$1
systemctl() { echo "$*" >> "$work/events"; }
curl() { return 0; }
install_panel panel.example.org 9443
'''
                r = subprocess.run(['bash','-euo','pipefail','-c',script,'test',tmp],capture_output=True)
                self.assertEqual(r.returncode == 0, valid, r.stderr)
                self.assertEqual('start x-ui.service' in (root/'events').read_text(), valid)
                self.assertEqual((root/'etc/systemd/system/x-ui.service.d/00-mirza-gate.conf').exists(), not valid)

                if valid:
                    self.assertIn('https://panel.example.org:9443/abc/', r.stdout.decode())
                    hook = (root/'etc/letsencrypt/renewal-hooks/deploy/mirza-xui').read_text()
                    self.assertIn(str(live), hook)
                    self.assertNotIn('bot.example.org', hook)

    def test_finish_after_standalone_mirza(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = root/'duo'
            lib = LIB.replace('/root/confmirza', str(root/'conf')).replace('/usr/local/bin/mirza', str(root/'cli'))
            def resume(answer):
                return subprocess.run(['bash','-euo','pipefail','-c',
                                       lib+'\nstat() { echo 0:700; }\nprepare_finish "$1"',
                                       'test',str(state)],input=answer,text=True,capture_output=True)
            self.assertNotEqual(resume('\n').returncode, 0)
            self.assertFalse(state.exists())
            (root/'conf').mkdir()
            (root/'cli').touch(mode=0o700)
            self.assertNotEqual(resume('n\n').returncode, 0)
            self.assertFalse(state.exists())
            result = resume('\n')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(state.stat().st_mode & 0o777, 0o700)
            self.assertEqual(resume('').returncode, 0)
            state.rmdir()
            state.symlink_to(root/'conf')
            self.assertNotEqual(resume('\n').returncode, 0)
