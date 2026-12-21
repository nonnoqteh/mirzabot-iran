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

    def test_visible_link(self):
        for direct in (True, False):
            with patch('builtins.input', return_value=sample()) as prompt:
                self.assertEqual(c.read_link(direct), c.configuration(sample()))
                self.assertIn('visible', prompt.call_args.args[0])
        with patch('builtins.input', return_value=''):
            self.assertIsNone(c.read_link(True))

    def test_enter_confirmations(self):
        for keyword in ('ENABLE', 'INSTALL'):
            for answer in ('', 'y', 'Yes', keyword):
                with patch('builtins.input', return_value=answer):
                    c.confirm('Continue', keyword, 'Cancelled.')
            for answer in ('n', 'No', 'typo'):
                with patch('builtins.input', return_value=answer), self.assertRaises(SystemExit):
                    c.confirm('Continue', keyword, 'Cancelled.')
            with patch('builtins.input', side_effect=EOFError), self.assertRaises(EOFError):
                c.confirm('Continue', keyword, 'Cancelled.')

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
        with patch.object(c,'php_check'),patch.object(c,'read_link',return_value=None),patch.object(c,'official') as official,patch.object(c,'apply') as apply,patch.object(c,'DATA',self.root/'unused'):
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


class Preflight(unittest.TestCase):
    def packages(self,series,version):
        return dict.fromkeys(c.required_packages(series),version)

    def test_php_floors_and_epoch(self):
        for series,version in [('8.5','8.5.12'),('8.4','8.4.27'),('8.5','1:8.5.13-2+ubuntu24.04.1')]:
            self.assertEqual(c.compatible(self.packages(series,version)),version)
        for version in ('8.5.4-0ubuntu1.8','1:8.5.4-0ubuntu1.8','8.5.12~rc1','(none)'):
            self.assertIsNone(c.compatible(self.packages('8.5',version)))

    def test_ppa_metadata(self):
        data=self.packages('8.5','8.5.13-2+ubuntu24.04.1')
        text=''.join(f'Package: {name}\nArchitecture: amd64\nVersion: {v}\n\n' for name,v in data.items())
        self.assertEqual(c.read_ppa(c.gzip.compress(text.encode())),data)
        del data['libapache2-mod-php8.5']
        self.assertIsNone(c.compatible(data))
        self.assertEqual(c.read_ppa(c.gzip.compress(b'')),{})

    def test_no_link_before_php(self):
        with patch.object(c,'DATA',Path('/does-not-exist')),patch.object(c,'php_check',side_effect=SystemExit('PHP unavailable')),patch.object(c,'read_link') as link,patch.object(c,'apply') as apply:
            with self.assertRaisesRegex(SystemExit,'PHP unavailable'): c.setup()
            link.assert_not_called()
            apply.assert_not_called()

    def test_empty_ppa_and_network_failure_differ(self):
        from unittest.mock import Mock
        for result,reason in [(Mock(stdout=c.gzip.compress(b'')),'No compatible'),(c.sp.CalledProcessError(6,'curl'),'Could not read')]:
            with patch.object(c.platform,'freedesktop_os_release',return_value={'ID':'ubuntu','VERSION_ID':'26.04'}),patch.object(c,'local_packages',return_value={}),patch.object(c,'run',side_effect=[Mock(stdout='amd64'),result]) as run:
                with self.assertRaisesRegex(SystemExit,reason): c.php_check()
                self.assertIn('resolute/main/binary-amd64',run.call_args.args[-1])

    def test_transient_curl_failure(self):
        from unittest.mock import Mock
        with patch.object(c.sp,'run',side_effect=[Mock(returncode=7),Mock(returncode=0,stdout=c.LOCAL+' 302')]),patch.object(c.time,'sleep'):
            c.test(True)


class Maintenance(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name)
        self.base=base
        self.start=Path.cwd()
        self.addCleanup(c.os.chdir,self.start)
        paths=dict(ROOT=base/'checkout', BIN=base/'bin', DATA=base/'data', UNIT=base/'units',
                   HOSTS=base/'hosts',CLI=base/'cli')
        for key in ('ROOT','BIN','DATA','UNIT'):
            paths[key].mkdir()
        self.enter_patch(patch.multiple(c,**paths))
        self.enter_patch(patch.object(c,'run'))
        c.units()
        c.CLI.write_text(str(c.ROOT/'connect.py'))
        c.HOSTS.write_text('127.0.0.1 localhost\n')
        (c.BIN/'xray').write_bytes(b'old')
        (c.DATA/'link.json').write_bytes(b'private')

    def enter_patch(self,ctx):
        obj=ctx.start()
        self.addCleanup(ctx.stop)
        return obj

    def test_xray_rollback(self):
        (c.DATA/'route-owned').touch()
        with patch.object(c.sp,'run') as state, patch.object(c,'install_binary',side_effect=lambda p:p.write_bytes(b'new')), patch.object(c,'test',side_effect=SystemExit('failed')), patch('builtins.input',return_value='y'):
            state.return_value.returncode=0
            with self.assertRaises(SystemExit): c.update_xray()
            self.assertEqual((c.BIN/'xray').read_bytes(),b'old')
            self.assertEqual(c.run.call_args.args,('systemctl','restart',c.XRAY))

    def test_disabled_stays_disabled(self):
        c.run.reset_mock()
        with patch.object(c.sp,'run') as state, patch.object(c,'install_binary',side_effect=lambda p:p.write_bytes(b'new')), patch('builtins.input',return_value='y'):
            state.return_value.returncode=3
            c.update_xray()
            c.run.assert_not_called()
            self.assertEqual((c.BIN/'xray').read_bytes(),b'new')

    def test_uninstall_scope(self):
        (self.base/'database').touch()
        (c.DATA/'unrelated').touch()
        with patch.object(c,'check_checkout'),patch.object(c,'git',side_effect=['','main','','']),patch('builtins.input',return_value='REMOVE'):
            c.uninstall()
        for path in (c.CLI,c.ROOT,c.BIN,c.UNIT/c.XRAY,c.UNIT/c.ROUTE,c.DATA/'link.json'):
            self.assertFalse(path.exists())
        self.assertTrue((c.DATA/'unrelated').exists())
        self.assertTrue((self.base/'database').exists())

    def test_removal_requires_confirmation(self):
        with patch.object(c,'check_checkout'),patch.object(c,'git',side_effect=['','main','','']),patch('builtins.input',return_value=''),self.assertRaises(SystemExit):
            c.uninstall()
        self.assertTrue(c.CLI.exists())

    def test_update_fast_forward(self):
        with patch.object(c,'check_checkout'), patch.object(c,'git',side_effect=['','new','','old','diff','']) as git,patch('builtins.input',return_value='y'):
            c.update()
            git.assert_called_with('merge','--ff-only','new')
