import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import connect as c


def sample():
    return ('vless://00000000-0000-4000-8000-000000000001@edge.example.org:443'
            '?type=xhttp&security=reality&sni=example.org&pbk=test-only&sid=abcd')


class Connector(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        p=patch.multiple(c,DATA=self.root,HOSTS=self.root/'hosts',UNIT=self.root)
        p.start()
        self.addCleanup(p.stop)

    def test_scoped_route(self):
        cfg=json.loads(c.configuration(sample()))
        inbound,=cfg['inbounds']
        self.assertEqual(inbound['protocol'],'tunnel')
        self.assertEqual(inbound['listen'],c.LOCAL)
        self.assertEqual(inbound['settings']['rewriteAddress'],'api.telegram.org')
        self.assertEqual(inbound['settings']['rewritePort'],443)
        self.assertIn('ip daddr '+c.LOCAL+' tcp dport 443',c.RULES)
        self.assertNotIn('flush',c.RULES)
        with self.assertRaises(ValueError):
            c.configuration(sample().replace('edge.example.org',c.API))

    def test_hosts_lifecycle(self):
        original='127.0.0.1 localhost\n# api.telegram.org\n'
        c.HOSTS.write_text(original)
        c.edit_hosts(True)
        c.edit_hosts(True)
        self.assertEqual(c.HOSTS.read_text().count(c.ENTRY),1)
        with c.HOSTS.open('a') as f: f.write('# added later\n')
        c.edit_hosts(False)
        self.assertEqual(c.HOSTS.read_text(),original+'# added later\n')
        self.assertEqual((c.DATA/'hosts.before').read_text(),original)

    def test_conflicts(self):
        for line in ['::1 API.Telegram.Org.', c.LOCAL+' other','1.1.1.1 test api.telegram.org']:
            with self.assertRaises(SystemExit): c.hosts_text(line,True)
        with patch.object(c,'has_table',return_value=True),patch.object(c,'run') as run:
            c.HOSTS.write_text('127.0.0.1 localhost\n')
            with self.assertRaises(SystemExit): c.route(True)
            run.assert_not_called()

    def test_failure_restores_config(self):
        path=c.DATA/'link.json'
        path.write_bytes(b'old')
        (c.DATA/'route-owned').touch()
        with patch.object(c,'run'),patch.object(c,'test',side_effect=SystemExit(1)):
            with self.assertRaises(SystemExit): c.apply(b'new')
        self.assertEqual(path.read_bytes(),b'old')
        self.assertEqual(path.stat().st_mode & 0o777,0o600)

    def test_direct_has_no_network_changes(self):
        with patch.object(c,'read_link',return_value=None),patch.object(c,'official') as official,patch.object(c,'apply') as apply,patch.object(c,'DATA',self.root/'unused'):
            c.setup()
            apply.assert_not_called()
            official.assert_called_once()

    def test_units(self):
        with patch.object(c,'run'): c.units()
        text=(c.UNIT/c.XRAY).read_text()
        self.assertIn('DynamicUser=yes',text)
        self.assertIn('LoadCredential=',text)
        self.assertNotIn('vless://',text)
        self.assertIn('route-off',(c.UNIT/c.ROUTE).read_text())

    def test_dynamic_user_access_under_private_umask(self):
        with patch.object(c,'BIN',self.root/'bin'):
            mask=c.os.umask(0o077)
            try:
                c.prepare_binary_dir(create=True)
                c.write(c.BIN/'xray',b'test',0o755)
                c.write(c.DATA/'link.json',b'test')
                self.assertEqual(c.BIN.stat().st_mode & 0o777,0o755)
                c.BIN.chmod(0o700)
                c.prepare_binary_dir()
                self.assertEqual(c.BIN.stat().st_mode & 0o777,0o755)
                self.assertEqual((c.BIN/'xray').stat().st_mode & 0o777,0o755)
                self.assertEqual(c.DATA.stat().st_mode & 0o777,0o700)
                self.assertEqual((c.DATA/'link.json').stat().st_mode & 0o777,0o600)
            finally:
                c.os.umask(mask)

    def test_refuse_symlink_for_binary_directory(self):
        with patch.object(c,'BIN',self.root/'bin'):
            c.BIN.symlink_to(c.DATA,target_is_directory=True)
            with self.assertRaises(SystemExit): c.prepare_binary_dir()
            self.assertEqual(c.DATA.stat().st_mode & 0o777,0o700)
