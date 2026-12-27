import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from pathlib import Path
from experimental_output import Sony,Driving,trigger,OFF
from controller import Service
from device_view import identify_layout
from sets import DEFAULT,profile
from startup_language import packs
class StudioTest(unittest.TestCase):
    def test_packs(self):
        data=packs()
        self.assertEqual(len(data),28)
        for d in data.values():self.assertIn('Custom',d['strings'])
    def test_settings(self):
        for feel in profile.FEELS:
            p=profile.public(dict(DEFAULT,driving_feel=feel,food_tear_1_ms=120,stronger_final_blows=False))
            self.assertEqual(profile.public(p),p)
            self.assertEqual(p['driving_feel'],feel)
    def test_usb(self):
        for kind,i in [('ds4',5),('sense',8)]:
            b=Sony.__new__(Sony);b.kind=kind;b.dev=Mock();buf=[1,128,128,128,128]+[0]*59
            buf[i]=32+8;buf[i+1]=16;b.dev.read.side_effect=[buf,[]]
            d=b.read()
            self.assertTrue(d['buttons']['a'] and d['buttons']['back'])
            self.assertFalse(d['buttons']['dpad_up'])
    def test_adaptive_stop(self):
        s=Service(Path('.'));b=Mock(kind='sense',name='DualSense',channels=4)
        try:
            with s.lock:
                s.backend=b;s.enabled=True;s.submit((0,0,0,0),(-80,0));s._write(s.command)
                self.assertEqual(b.send.call_args.args[0][22:33],trigger(80,True))
                s.stop();b.write.assert_called_with((0,0,0,0))
                self.assertIsNone(s.forces)
        finally:s.close()
    def test_detection(self):
        for title,key in [('DualShock 4','ds4'),('DualSense USB','dualsense'),('Steam Deck','deck'),('Steam Controller','steam'),('XInput','xbox')]:
            s=SimpleNamespace(backend=SimpleNamespace(name=title),selected_route='minput',rows=[])
            self.assertEqual(identify_layout(s),key)
