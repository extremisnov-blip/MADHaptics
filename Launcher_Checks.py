import unittest,tempfile,sys
from unittest.mock import MagicMock,patch
from pathlib import Path
import launcher
from launcher import Session,shortcut_args,target_path
import FinalTest,settings_panel

class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.ui=MagicMock()
        self.ui.worker=None
        self.ui.vars={k:MagicMock() for k in ('auto_scan','auto_tray','auto_close')}
        for v in self.ui.vars.values():v.get.return_value=True
        self.s=Session(self.ui,Path('App.ico'))
    def test_profiles(self):
        base=settings_panel.read_profile({'road':'refined','schema':1})
        for key in self.ui.vars:self.assertIs(base[key],True)
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'prefs.json'
            with patch.object(settings_panel,'PATH',f):
                for k in self.ui.vars:base[k]=False
                settings_panel.save(base)
                self.assertEqual(settings_panel.load(),base)
    def test_target(self):
        with tempfile.TemporaryDirectory() as d:
            for suffix in ['.exe','.lnk','.url']:
                path=Path(d)/("Lukky's Game & Steam"+suffix)
                path.touch()
                self.assertEqual(target_path(['--launch-game',str(path)]),path)
                exe,args=shortcut_args(path)
                self.assertIn('--launch-game "'+str(path)+'"',args)
                with patch.object(sys,'frozen',True,create=True):
                    self.assertNotIn('Arbiter.py',shortcut_args(path)[1])
            with self.assertRaises(ValueError):target_path(['--launch-game',str(Path(d)/'none.lnk')])
    def test_scan(self):
        with patch('launcher.game_running',return_value=True) as probe:
            self.s.scan()
            self.ui.start.assert_not_called()
            self.s.scan()
            self.ui.start.assert_called_once()
            self.ui.root.after.assert_called_with(2000,self.s.scan)
            self.s.busy=True;self.s.scan()
            self.s.busy=False;self.s.paused=True;self.s.scan()
            self.s.paused=False;self.ui.vars['auto_scan'].get.return_value=False;self.s.scan()
            self.assertEqual(probe.call_count,2)
    def test_retry(self):
        self.ui.worker=MagicMock(error='Embedded reader stopped during initialization',reader_thread=None)
        self.ui.worker.is_alive.return_value=False
        self.s.seen=True
        with patch('launcher.game_running',return_value=True),patch('launcher.time.monotonic',return_value=10) as clock:
            self.s.scan()
            for wait in (2,4,8,12):
                self.s.ended()
                self.assertFalse(self.s.paused)
                calls=self.ui.start.call_count
                self.s.scan()
                self.assertEqual(calls,self.ui.start.call_count)
                clock.return_value+=wait
                self.s.scan()
                self.assertEqual(calls+1,self.ui.start.call_count)
            self.s.ended()
            self.assertTrue(self.s.paused)
    def test_verification_stops(self):
        self.ui.worker=MagicMock(error='not a verified XInputSetState export',reader_thread=None)
        self.s.automatic=True
        self.s.ended()
        self.assertTrue(self.s.paused)
    def test_retry_cancel(self):
        self.s.automatic=True
        self.s.manual=True
        self.s.ended()
        self.assertTrue(self.s.paused)
        self.assertEqual(self.s.failures,0)
    def test_manual(self):
        self.s.connected=self.s.manual=True
        self.s.ended()
        self.assertTrue(self.s.paused)
        self.ui.root.after_idle.assert_not_called()
    def test_failed_connection(self):
        self.s.ended()
        self.assertTrue(self.s.paused)
        self.ui.root.deiconify.assert_called_once()
        self.ui.root.after_idle.assert_not_called()
    def test_disconnect(self):
        self.s.connected=True;self.s.ended()
        self.ui.root.after_idle.assert_called_once_with(self.ui.close)
    def test_stay(self):
        self.ui.vars['auto_close'].get.return_value=False
        self.s.connected=True;self.s.ended()
        self.ui.root.after_idle.assert_not_called()
        self.assertFalse(self.s.paused)
    def test_countdown(self):
        self.s.tray=MagicMock(visible=True)
        with patch.object(launcher.tk,'Button'):
            self.s.ready()
            for n in range(5,0,-1):
                self.assertIn(str(n)+' second',self.s.banner.configure.call_args.kwargs['text'])
                delay,callback=self.ui.root.after.call_args.args
                self.assertEqual(delay,1000)
                callback()
            self.ui.root.withdraw.assert_called_once()
    def test_cancel(self):
        self.s.tray=MagicMock(visible=True)
        with patch.object(launcher.tk,'Button'):
            self.s.ready()
            scheduled=self.ui.root.after.call_args.args[1]
            self.s.cancel();scheduled()
            self.ui.root.withdraw.assert_not_called()
    def test_existing_instance(self):
        self.s.instance=MagicMock()
        self.s.instance.requested.return_value=True
        self.s.pump()
        self.ui.root.deiconify.assert_called_once()
