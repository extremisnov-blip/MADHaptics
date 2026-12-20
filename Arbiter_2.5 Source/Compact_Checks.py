import unittest
from unittest.mock import MagicMock,patch
import compact_ui as ui
import support25,languages

class CompactTests(unittest.TestCase):
    def test_dimensions(self):
        self.assertEqual(ui.size(1920,1080),(620,610))
        self.assertLess(ui.size(1024,720)[1],650)
    def test_circle(self):
        self.assertTrue(ui.hit(18,18))
        self.assertFalse(ui.hit(3,3))
        self.assertFalse(ui.hit(35,18))
    def test_outline(self):
        w=MagicMock()
        w.outline_ready=False
        ui.outline(w,'#333333','#eeeeee','#ff9900')
        cfg=w.configure.call_args.kwargs
        self.assertEqual(cfg['fg'],cfg['activeforeground'])
        for call,expected in zip(w.bind.call_args_list,['#ff9900','#333333'],strict=True):
            call.args[1](None)
            w.configure.assert_called_with(highlightbackground=expected)
    def test_spanish(self):
        with patch.object(languages,'code','es'),patch('easter.marker',side_effect=[False,True]):
            self.assertIn('Goku',support25.joke(MagicMock()))
            self.assertIn('luz',support25.joke(MagicMock()))
    def test_others(self):
        with patch('easter.marker') as marker:
            for code in languages.PACKS:
                if code=='es':continue
                with patch.object(languages,'code',code):
                    self.assertEqual(bool(support25.joke(MagicMock())),code in ('ru','pt-BR','hi','zh-CN','zh-TW'))
            marker.assert_not_called()
    def test_pulse(self):
        from types import SimpleNamespace
        with patch('compact_ui.tk.Canvas') as canvas,patch('compact_ui.tk.Label'):
            action=MagicMock()
            c=ui.circle(None,action)
            handlers={k.args[0]:k.args[1] for k in c.bind.call_args_list}
            pos=SimpleNamespace(x=18,y=18)
            handlers['<ButtonPress-1>'](pos)
            self.assertEqual(c.itemconfigure.call_args.kwargs['fill'],'#8c101a')
            handlers['<ButtonRelease-1>'](pos)
            action.assert_called_once()
            c.after.call_args.args[1]()
            self.assertEqual(c.itemconfigure.call_args.kwargs['fill'],'#e33235')
