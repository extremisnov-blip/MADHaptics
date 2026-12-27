import unittest
import sys,queue,tempfile
from pathlib import Path
from unittest.mock import patch,MagicMock
from types import SimpleNamespace
import settings_panel as settings
import experimental_output as hw
from experimental_panel import trial
from output_route import GuardedOutput
from FinalTest import Runtime

def opts(device='sense',**flags):
    return dict(settings.BASE,experimental=device,**flags)
def engine():
    d=SimpleNamespace(driving=True,airborne=False,gear=1,input=(0,180,1),pulses={},readings=lambda *a:[1])
    return SimpleNamespace(drive=d,native_enabled=True,position='driver',cfg=opts(),focused=False,envelope=1)
def fake(pid=0xce6,bus=1,usage=5,page=1):
    h=MagicMock()
    h.enumerate.return_value=[dict(product_id=pid,path=b'sony',bus_type=bus,usage=usage,usage_page=page)]
    h.device.return_value.write.side_effect=len
    h.device.return_value.send_feature_report.side_effect=len
    return h

class Hardware(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(settings.read_profile({'road':'refined'})['experimental'],'off')
        self.assertEqual(settings.BASE['backend'],'minput')
        for key in ('adaptive','shifts','translate','pads'):self.assertIs(settings.BASE[key],True)
    def test_roundtrip(self):
        self.assertEqual(settings.read_profile({'experimental':'steam'})['experimental'],'steam_deck')
        with tempfile.TemporaryDirectory() as f,patch.object(settings,'PATH',Path(f)/'profile.json'):
            settings.save(opts(translate=True,adaptive=True,shifts=True))
            d=settings.load()
            self.assertEqual(d['experimental'],'sense')
            self.assertTrue(d['translate'] and d['adaptive'] and d['shifts'])
        with self.assertRaises(ValueError):settings.read_profile(opts('other'))
    def test_filter(self):
        for h in (fake(bus=2),fake(0x555),fake(page=2)):
            with self.assertRaises(RuntimeError):hw.find_device(h,'sense')
        h=fake();h.enumerate.return_value.append(dict(h.enumerate.return_value[0],path=b'other'))
        with self.assertRaises(RuntimeError):hw.find_device(h,'sense')
    def test_reports(self):
        v=(45,75,100,0)
        self.assertEqual(hw.sony_report('ds4',v),bytes([5,1,0,0,0,255])+bytes(26))
        p=hw.sony_report('sense',v)
        self.assertEqual(len(p),48)
        self.assertEqual(p[3:5],bytes((0,255)))
        self.assertEqual(p[11:22],hw.trigger(75))
        self.assertEqual(p[22:33],hw.trigger(45))
        self.assertEqual(p[20],28)
        self.assertEqual(p[33:],bytes(15))
        self.assertEqual(hw.sony_report('sense',hw.ZERO)[11:33],hw.OFF*2)
    def test_resistance(self):
        d=hw.Driving(opts(adaptive=True,shifts=True))
        e=engine()
        def sample(t,g):
            e.drive.input=(0,210,t);e.drive.gear=g
            return d.frame(e,t,hw.ZERO)[1]
        first=sample(1,1)
        self.assertEqual(first[0],0x21)
        self.assertEqual(sample(2,2),hw.OFF)
        kick=sample(2.06,2)
        self.assertEqual(kick,hw.trigger(54,True))
        self.assertNotEqual(sample(2.15,2),first)
        sample(3,5)
        self.assertNotEqual(sample(3.2,5),sample(6.5,5))
        e.drive.pulses['boost']=(7,[])
        self.assertEqual(sample(7.03,5),hw.trigger(90,True))
        e.drive.airborne=True
        self.assertEqual(sample(7.05,5),hw.OFF)
    def test_brake_and_cut(self):
        e=engine();d=hw.Driving(opts(adaptive=True))
        e.drive.input=(150,0,1)
        self.assertEqual(d.frame(e,1,hw.ZERO)[0][0],0x21)
        self.assertEqual(d.frame(e,2,hw.ZERO),(hw.OFF,hw.OFF))
        e.cfg['vehicle_triggers']='off'
        self.assertEqual(d.frame(e,1,hw.ZERO),(hw.OFF,hw.OFF))
    def test_guard(self):
        h=fake()
        with patch.dict(sys.modules,hid=h):
            r=hw.open_route(opts(adaptive=True))
            g=GuardedOutput(r,start=False)
            r.live(engine(),1,hw.ZERO)
            self.assertEqual(r.cached[11],0x21)
            g.trip('watchdog')
            self.assertEqual(r.cached[11:33],hw.OFF*2)
            g.close()
            h.device.return_value.close.assert_called_once()
    def test_virtual(self):
        with patch('minput.XInputRoute') as x:
            self.assertIs(hw.open_route(opts('virtual')),x.return_value)
            x.assert_called_once_with(required_slot=0)
    def test_pad(self):
        h=fake(0x1302,1,1,0xff00)
        with patch.dict(sys.modules,hid=h),patch('minput.XInputRoute') as x:
            r=hw.open_route(opts('steam_controller',pads=True))
            r.write((55,25,30,15))
            x.return_value.write.assert_called_with((0,0,30,15))
            calls=h.device.return_value.send_feature_report.call_args_list
            self.assertEqual([c.args[0][3] for c in calls],[1,0])
            self.assertEqual(len(calls[0].args[0]),65)
            r.close()
    def test_steam_generation_split(self):
        for pid in (0x1102,0x1205):
            h=fake(pid,1,1,0xff00)
            with patch.dict(sys.modules,hid=h):
                with self.assertRaises(RuntimeError):hw.find_device(h,'steam_controller')
        with patch('minput.XInputRoute') as x:
            x.return_value.channels=2
            r=hw.open_route(opts('steam_deck'))
            self.assertEqual(r.channels,2)
            self.assertIn('Steam Deck',r.name)
            x.return_value.close.assert_not_called()
    def test_cleanup(self):
        h=fake()
        with patch.dict(sys.modules,hid=h),patch('experimental_panel.time.sleep'):
            trial(opts(adaptive=True),'resistance')
            dev=h.device.return_value
            self.assertEqual(dev.write.call_args.args[0][11:33],hw.OFF*2)
            dev.close.assert_called_once()
    def test_failure(self):
        h=fake();h.device.return_value.write.side_effect=OSError('unplugged')
        with patch.dict(sys.modules,hid=h),self.assertRaises(OSError):trial(opts(),'body')
        h.device.return_value.close.assert_called_once()
    def test_zero_motor_frame(self):
        h=fake()
        with patch.dict(sys.modules,hid=h):
            a=Runtime(queue.Queue(),True,'all')
            a.experimental=opts(adaptive=True)
            a.route=hw.open_route(a.experimental)
            a.guard=GuardedOutput(a.route,start=False)
            a.engine=engine()
            a.engine.sample=lambda t:(hw.ZERO,False)
            a.engine.mix=lambda *args:(hw.ZERO,'idle')
            a.engine.routed=[0,0];a.engine.effects=[]
            a.engine.reservation=lambda t:[]
            a.write_frame(1,0)
            self.assertEqual(a.route.cached[11],0x21)
            a.write_frame(2,1)
            self.assertEqual(a.route.cached[11],5)
            a.guard.close()
