import unittest
from adrenaline import Adrenaline,envelope
from Integration_Checks import engine,play,frame,D,ZERO

class AdrenalineChecks(unittest.TestCase):
    def test_latch(self):
        a=Adrenaline()
        self.assertTrue(a.trigger(1,42,'fall'))
        self.assertFalse(a.trigger(1.7,60,'fall'))
        a.recover(2)
        self.assertEqual(a.heart['start'],1)
        self.assertTrue(a.trigger(2.1,60,'fall'))
        self.assertEqual(a.heart['start'],2.1)
        self.assertEqual(envelope(a.heart,7.1),ZERO)
        a.cancel()
        self.assertIsNone(a.heart)
    def test_settings(self):
        for mode,source,expected in [('full','vehicle reaction',True),('falls','vehicle reaction',False),('falls','fall',True),('off','fall',False)]:
            e=engine(adrenaline=mode)
            e.adrenaline_start(1,42,source)
            self.assertEqual(e.adrenaline.heart is not None,expected)
    def test_special(self):
        e=engine()
        e.adrenaline_start(1,42,'fall')
        e.effect(1,'Grand · test',1,lambda a:ZERO,100)
        e.tick(1.01)
        self.assertIsNone(e.adrenaline.heart)
    def test_full_strength_and_tail(self):
        a=Adrenaline()
        a.trigger(1,60,'vehicle reaction')
        levels=[envelope(a.heart,1+i*.01)[2] for i in range(501)]
        self.assertEqual(levels[0],60)
        self.assertEqual(max(levels[100:180]),60)
        self.assertLess(max(levels[400:450]),20)
        self.assertEqual(levels[500],0)
