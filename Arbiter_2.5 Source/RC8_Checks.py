import unittest
from unittest.mock import patch,MagicMock
from types import SimpleNamespace
from new_driving import ShiftResponse, DriveTexture, shift_peak
from calculated_drive import LiveRoad
from Integration_Checks import engine
from Experimental_Checks import engine as hardware,opts
import experimental_output as hw
import settings_panel as prefs
import asi_config
import tempfile
from pathlib import Path

class ResponseChecks(unittest.TestCase):
    def shift(self,rt,rate=6,elapsed=1,gear=2):
        r=ShiftResponse()
        for i in range(round(elapsed*100)):
            r.observe(i/100,gear-1,rt,10+rate*i/100,False)
        r.observe(elapsed,gear,rt,10+rate*elapsed,True)
        return r

    def test_pressure_grace(self):
        for rt,expected in [(51,27),(102,29),(153,31),(204,32),(255,34)]:
            r=self.shift(rt)
            self.assertEqual(round(r.target(2,rt,3)),expected)
        self.assertEqual(self.shift(255,gear=5).target(5,255,30),42)

    def test_slow_or_short_gearing(self):
        for rate,t in ((.25,1),(6,4),(5,.15),(-2,1)):
            self.assertEqual(self.shift(128,rate,t).target(2,128,7),7)
        mid=self.shift(128,2.5).target(2,128,7)
        self.assertTrue(7<mid<30)

    def test_vehicle_learning(self):
        r=self.shift(255,6,2)
        self.assertGreater(r.typical[2],1.6)
        self.assertEqual(r.typical[3],1.6)
        self.assertEqual(self.shift(120,6,2).typical[2],1.6)
        r.clear()
        self.assertGreater(r.typical[2],1.6)
        self.assertEqual(ShiftResponse().typical[2],1.6)
        self.assertEqual(r.weight,0)

    def test_no_stale_weight(self):
        for speed,rt in [(None,255),(12,0)]:
            r=self.shift(255)
            r.observe(1.1,2,rt,speed,False)
            self.assertEqual(r.weight,0)

    def run_shift(self,rt,rate,calc=True):
        tx=DriveTexture()
        tx.live_mode=True
        tx.calculated=calc
        road=LiveRoad()
        car=SimpleNamespace(drive_texture=tx,calculated=calc,drive_turbulence=False,
            drive_strong_climb=True,drive_cruise=True,rev_active=None,readings=lambda *args:[])
        for i in range(133):
            t=i*.01
            g=1 if i<100 else 2
            shift=100<=i<132
            speed=10+rate*t
            base=tx.sample(t,g,(0,rt),speed,True,shift,strength='recommended')
            out=road.mix(t,car,base,speed,True,shift,(0,rt))
            if i==0 and rt==255:self.assertEqual(base[1],34 if calc else 18)
        return tx,out

    def test_actual_mixer(self):
        tx,strong=self.run_shift(255,6)
        _,slow=self.run_shift(255,.2)
        self.assertEqual(strong[:2],(34,34))
        self.assertEqual(slow[:2],(23,23))
        self.assertEqual(strong[2:],slow[2:])
        self.assertEqual(self.run_shift(255,6,False)[1][:2],(23,23))
        self.assertEqual(self.run_shift(102,6)[1][:2],(29,29))
        self.assertEqual(self.run_shift(102,.2)[1][:2],(4,4))

    def test_adapted_routes(self):
        tx,out=self.run_shift(102,6)
        e=engine()
        e.configure(prefs.BASE)
        e.drive.drive_texture=tx
        for channels in (2,4):
            e.hardware_channels=channels
            result=e.project(out,'road')
            if channels==2:
                self.assertEqual(result[:2],(0,0))
                self.assertGreater(result[3],out[3])
            else:self.assertEqual(result,out)
        with patch.object(hw,'USB'):
            pads=hw.Pads(MagicMock())
            pads.usb.dev.send_feature_report.side_effect=len
            pads.write(out)
            self.assertEqual(pads.usb.dev.send_feature_report.call_count,2)

    def test_sony(self):
        e=hardware()
        d=hw.Driving(opts())
        e.drive.live_mode=e.drive.calculated=True
        e.drive.trigger_gain=1
        tx,out=self.run_shift(102,6)
        e.drive.drive_texture=tx
        e.road_triggers=out[:2]
        e.drive.input=(0,102,1.)
        d.frame(e,1.,out)
        e.drive.gear=2
        d.frame(e,1.01,out)
        self.assertEqual(d.frame(e,1.07,out)[1],hw.trigger(78*.85,True))
        self.assertEqual(d.frame(e,1.13,out)[1],hw.trigger(12+29*1.8,True))

    def test_saved_mix_migration(self):
        self.assertEqual(prefs.VALUES['output'],('normal','adapt'))
        cfg=dict(prefs.BASE,output='mix',trigger_strength='high')
        self.assertEqual(prefs.read_profile(cfg),dict(cfg,output='adapt'))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'MADHaptics.ini'
            asi_config.export(path,cfg)
            self.assertIn('output=adapt',path.read_text())
            path.write_text(path.read_text().replace('output=adapt','output=mix'))
            self.assertEqual(asi_config.read(path)['output'],'adapt')
