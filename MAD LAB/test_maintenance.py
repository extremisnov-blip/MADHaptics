import unittest, tempfile, xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from controller import Service, ZERO
from controller_art import svg
from wgi_route import WGI
from test_desktop import Fake
ROOT=Path(__file__).resolve().parent
class Controller(Fake):
    name='Mock WGI';channels=4;connection='Mock USB'
    def connected(self):return not self.closed
class Xi(Fake):
    name='XInput';channels=2;connection='USB test'
    def slots(self):return [0]
    def state(self,i):return True
class Maintenance(unittest.TestCase):
    def test_wgi_preferred(self):
        svc=Service(ROOT);fake=Controller()
        try:
            with patch('controller.inventory',return_value=([],[],Xi())),patch('wgi_route.WGI',return_value=fake):svc.scan('auto')
            self.assertIs(svc.backend,fake);self.assertFalse(svc.qualified)
        finally:svc.close()
    def test_fallback(self):
        svc=Service(ROOT);xi=Xi()
        try:
            with patch('controller.inventory',return_value=([],[],xi)),patch('wgi_route.WGI',side_effect=RuntimeError('not ready')):svc.scan('auto')
            self.assertIs(svc.backend,xi);self.assertFalse(svc.enabled);self.assertFalse(svc.qualified)
        finally:svc.close()
    def test_disconnect(self):
        svc=Service(ROOT);fake=Controller();svc.backend=fake;svc.qualified=svc.enabled=True
        try:
            svc.submit((20,20,40,40));fake.closed=True;self.assertFalse(svc.healthcheck());self.assertIsNone(svc.backend);self.assertFalse(svc.qualified);self.assertFalse(svc.enabled);self.assertEqual(svc.command,ZERO)
        finally:svc.close()
    def test_live_read_flags_and_triggers(self):
        pad=WGI.__new__(WGI);pad.pad=SimpleNamespace(get_current_reading=lambda:SimpleNamespace(buttons=4|64|1024,left_trigger=1.,right_trigger=.5,left_thumbstick_x=.5,left_thumbstick_y=.75,right_thumbstick_x=0.,right_thumbstick_y=-1.))
        with patch('wgi_route.apartment'):state=pad.read()
        self.assertEqual(state['lt'],255);self.assertEqual(state['rt'],128);self.assertTrue(state['buttons']['a']);self.assertTrue(state['buttons']['dpad_up']);self.assertTrue(state['buttons']['lb']);self.assertFalse(state['buttons']['b'])
        art=svg(input_state=state);ET.fromstring(art);self.assertIn('rotate(-20.000 95 238)',art);self.assertIn('rotate(10.039 863 238)',art);self.assertIn('cx="357.50" cy="205.25"',art)
    def test_original_geometry_and_no_grid(self):
        art=svg();self.assertIn('M54 177 H138',art);self.assertIn('translate(958 0) scale(-1 1)',art);self.assertNotIn('TRAVEL',art);self.assertNotIn('VECTOR CONCEPT',art);self.assertNotIn('MAIN CONTROLLER',art);self.assertIn('M479 135H378',art);self.assertNotIn('M479 110V495',art)
if __name__=='__main__':unittest.main()
