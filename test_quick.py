"""Run with python3 -m unittest test_quick."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, call, Mock
import manage


class Quick(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d=Path(tmp.name)
        (d/'quick-started').touch()
        self.log=Mock()
        overrides=dict(STATE=d,CONFIG=d/'config',APP=d/'app')
        for key in ('control','verify','timers','probe','up','run'):
            overrides[key]=getattr(self.log,key)
        self.log.run.return_value=''
        for change in (patch.multiple(manage,**overrides),patch('socket.socket'),
                       patch('builtins.input',side_effect=['bad','demo.example.org','12345','']),
                       patch('getpass.getpass',side_effect=['123:'+'x'*26,'']),
                       patch('time.sleep')):
            change.start()
            self.addCleanup(change.stop)

    def test_retry_and_repeat(self):
        self.log.probe.side_effect=[SystemExit(1),None]
        manage.quick_install()
        manage.quick_install()
        self.assertEqual(self.log.mock_calls[-6:],[
            call.up(quick=True),call.probe(),call.probe(),call.verify(),
            call.timers(),call.control('publish','preserve')])
        self.assertFalse(manage.load()['panel'])
        self.assertFalse(manage.load()['external'])

    def test_failed_probe(self):
        self.log.probe.side_effect=SystemExit(1)
        with self.assertRaises(SystemExit):
            manage.quick_install()
        self.log.control.assert_not_called()
        self.assertFalse((manage.STATE/'quick-ready').exists())


class Registry(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        self.env = d/'compose.env'
        self.original = 'REGISTRY=docker.io\nCOMPOSE_PROFILES=standalone,xray\n'
        self.env.write_text(self.original)
        self.error = manage.sp.CalledProcessError(1, 'docker')
        state = patch.object(manage, 'STATE', d)
        state.start()
        self.addCleanup(state.stop)

    def test_cached_images(self):
        with patch('manage.sp.run',return_value=Mock(returncode=0)) as run:
            manage.quick_registry()
            self.assertEqual(run.call_count, 4)
            self.assertTrue(all(c.args[0][1]=='image' for c in run.call_args_list))

    def test_switch_and_reuse(self):
        with patch('manage.ensure_images',side_effect=[self.error,None,None]) as images, patch('builtins.input',return_value='y') as ask:
            manage.quick_registry()
            manage.quick_registry()
            self.assertEqual(images.call_args_list,[call('docker.io'),call(manage.MIRROR),call(manage.MIRROR)])
            ask.assert_called_once()
        self.assertEqual(self.env.read_text(),self.original.replace('docker.io',manage.MIRROR))

    def test_declined_or_failed(self):
        for reply, count in [('',1),('y',2)]:
            with patch('manage.ensure_images',side_effect=self.error) as images, patch('builtins.input',return_value=reply):
                with self.assertRaises(SystemExit):
                    manage.quick_registry()
                self.assertEqual(images.call_count,count)
                self.assertEqual(self.env.read_text(),self.original)


class PanelPassword(unittest.TestCase):
    def setUp(self):
        from unittest.mock import mock_open
        self.tty=mock_open()
        self.control=Mock()
        self.save=Mock()
        for change in (patch('builtins.open',self.tty),patch('manage.control',self.control),
                       patch('manage.save',self.save)):
            change.start()
            self.addCleanup(change.stop)

    def test_generate(self):
        with patch('getpass.getpass',return_value=''), patch('sys.stdout') as out:
            manage.set_panel_password()
            out.write.assert_not_called()
        value=self.control.call_args.kwargs['data'].decode()
        self.assertRegex(value,r'^[A-Za-z0-9_-]{24}$')
        self.assertEqual(self.tty().write.call_args_list.count(call(value)),1)
        self.save.assert_called_once_with(manage.STATE/'panel-ready','ok')

    def test_retry_custom(self):
        v='a'*16
        with patch('getpass.getpass',side_effect=['short','a'*73,v,'wrong',v,v]):
            manage.set_panel_password()
        self.control.assert_called_once_with('password',data=v.encode())
        self.assertNotIn(call(v),self.tty().write.call_args_list)

    def test_failed_write(self):
        self.control.side_effect=manage.sp.CalledProcessError(1,'docker')
        with patch('getpass.getpass',return_value=''),self.assertRaises(manage.sp.CalledProcessError):
            manage.set_panel_password()
        self.tty().write.assert_not_called()
        self.save.assert_not_called()


class Manager(unittest.TestCase):
    def test_release_settings(self):
        ref='b'*40
        old='STATE=/private\nREGISTRY=docker.io\nCOMPOSE_PROFILES=standalone,xray\nMIRZA_IMAGE=old\n'
        env=manage.release_env(old,'app:next','new_db','new_storage',ref)
        self.assertIn('COMPOSE_PROFILES=standalone,xray',env)
        self.assertEqual(env.count('MIRZA_IMAGE='),1)
        self.assertIn('MIRZA_REF='+ref,env)
        self.assertNotIn('old',env)
        with self.assertRaises(SystemExit):
            manage.release_env(old,'x','y','z','main')

    def test_cancel_before_build(self):
        with patch.object(manage,'upstream',return_value='b'*40), patch.object(manage,'current_ref',return_value='a'*40), patch.object(manage,'load',return_value={'external':False}), patch('builtins.input',return_value=''), patch.object(manage,'build_release') as build:
            with self.assertRaises(SystemExit): manage.update()
            build.assert_not_called()

    def test_current(self):
        with patch.object(manage,'upstream',return_value='a'*40), patch.object(manage,'current_ref',return_value='a'*40), patch.object(manage,'build_release') as build:
            manage.update()
            build.assert_not_called()
