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
