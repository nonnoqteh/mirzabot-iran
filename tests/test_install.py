import os
import shutil
import unittest
from pathlib import Path
from unittest.mock import patch
import tempfile
import json
import urllib.parse
import manage
from runtime.prepare import prepare
from runtime.proxy import convert


def example():
    return 'vless://00000000-0000-4000-8000-000000000001@edge.example.org:443?' + urllib.parse.urlencode(dict(
        type='xhttp', security='reality', sni='example.org', pbk='test-only', sid='abcd',
        path='/data', extra='{"mode":"packet-up","headers":{"Accept":"text/plain"}}'))


class Installer(unittest.TestCase):
    def test_proxy(self):
        c=convert(example())
        inbound,=c['inbounds']
        self.assertEqual(inbound['listen'],'127.0.0.1')
        settings=c['outbounds'][0]['streamSettings']['xhttpSettings']
        self.assertEqual(settings['mode'],'packet-up')
        self.assertEqual(settings['extra']['headers']['Accept'],'text/plain')

    def test_bad_proxy(self):
        for x in ('',example()+'&type=xhttp',example().replace('reality','tls'),example().replace('abcd','a')):
            with self.assertRaises(ValueError):
                convert(x)

    def test_domain(self):
        for host in ('', '1.2.3.4','*.example.org','bad\n{}','demo..org','https://demo.com', 'demo.com/path'):
            self.assertFalse(manage.domain_ok(host))
        self.assertTrue(manage.domain_ok('bot.example.org'))

    def test_routes(self):
        for enabled in (False,True):
            cfg=manage.render('bot.example.org',enabled)
            self.assertEqual('/panel/' in cfg,enabled)
            self.assertIn('handle /hook.php',cfg)
            self.assertNotIn('handle /cronbot',cfg)
            self.assertNotIn('BOT_DOMAIN',cfg)
            self.assertIn('header_up X-Mirza-IP {remote_host}',cfg)

    def test_first_run(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            token='12345:'+'x'*32
            with patch.multiple(manage,STATE=base,APP=base/'app',CONFIG=base/'app/config.json'), \
                 patch.object(manage,'run',side_effect=['','{"front":{}}']), \
                 patch('builtins.input',side_effect=['bot.example.org','123456','y','front','edge','n','']), \
                 patch('getpass.getpass',side_effect=[token,example()]):
                manage.configure()
                self.assertEqual(manage.load()['token'],token)
                self.assertNotIn(token,(base/'compose.env').read_text())
                self.assertTrue((base/'app/proxy').exists())
                self.assertNotIn('standalone',(base/'compose.env').read_text())
                with self.assertRaises(SystemExit):
                    manage.configure()

    def test_network_name(self):
        self.assertTrue(manage.docker_name('example_front-end'))
        for x in ('-bad','a\nb','x y','./secret'):
            self.assertFalse(manage.docker_name(x))

    @unittest.skipUnless(os.environ.get('MIRZA_SOURCE'),'Set MIRZA_SOURCE to a clean upstream checkout')
    def test_adapter(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'source'
            shutil.copytree(os.environ['MIRZA_SOURCE'],root,ignore=shutil.ignore_patterns('.git'))
            prepare(root)
            self.assertIn('CURLPROXY_SOCKS5_HOSTNAME',(root/'botapi.php').read_text())
            self.assertIn('storage/.run.lock',(root/'cronbot/run.php').read_text())
            self.assertIn('CURLOPT_SSL_VERIFYPEER, true',(root/'request.php').read_text())
            self.assertNotIn('{API_KEY}',(root/'config.php').read_text())
            with self.assertRaises(ValueError): prepare(root)


if __name__=='__main__':
    unittest.main()
