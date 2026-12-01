import unittest
from intensity_settings import scale_native,scale_combat,COMBAT_GAINS,NATIVE_OPTIONS,load_settings
from MadMax_HapticArbiter_Capture import GameplayMixer,HapticArbiter,PROFILES,custom_claim,Vehicle
from tempfile import TemporaryDirectory
from pathlib import Path
Z=(0,0,0,0)
class MadPresets(unittest.TestCase):
    def arb(self,mode='mad_max',driving=False,claim=False,left=32768,right=16384,**kw):
        a=HapticArbiter(origin_proxy=True,native_intensity=mode,**kw);a.driving=driving
        a.update(dict(type='native_request',left=left,right=right,count=1,live=True,fault=None,age_ms=0),1,claim,driving)
        return a
    def test_native_modes(self):
        for mode,foot,car in [('mad_max_of',True,False),('mad_max_iv',False,True),('mad_max',True,True)]:
            for driving,on in [(False,foot),(True,car)]:
                a=self.arb(mode,driving)
                self.assertEqual(a.decide(1.01,Z,False),(30,30,100,50) if on else (0,0,50,25))
                self.assertEqual(a.native,(0,0,50,25))
    def test_peak_only(self):
        a=self.arb(mode='very_high',left=29490,right=0)
        self.assertEqual(a.decide(1.01,Z,False),(0,0,90,0))
        a.update(dict(type='native_request',left=0,right=0,count=2,live=True,fault=None,age_ms=0),1.02,False)
        self.assertEqual(a.decide(1.03,Z,False),Z)
    def test_suppressed_and_expiry(self):
        a=self.arb(claim=True)
        self.assertEqual(a.decide(1.01,Z,False),Z)
        self.assertEqual(a.decide(1.01,(0,0,100,0),True),(0,0,100,0))
        self.assertEqual(a.decide(1.6,Z,False),Z)
    def test_admitted_body_channel(self):
        a=self.arb()
        self.assertEqual(a.decide(1.01,(0,0,100,0),True),(0,0,100,50))
        self.assertEqual(a.decide(1.01,(0,0,0,20),True),(30,30,100,20))
        self.assertEqual(a.decide(1.01,Z,True),Z)
    def test_protected_triggers(self):
        a=self.arb();a.icon_body_claim=False
        self.assertEqual(a.decide(1.01,(40,40,0,0),True),(40,40,100,50))
        a.icon_body_claim=None;a.ready_body_passthrough=True
        self.assertEqual(a.decide(1.01,(100,100,0,0),True),(100,100,100,50))
        a.ready_body_passthrough=False;a.telegraph_reserved=True
        self.assertEqual(a.decide(1.01,Z,False),(0,0,100,50))
    def test_vehicle_mix(self):
        a=self.arb(driving=True,claim=True)
        self.assertEqual(a.decide(1.01,(0,80,60,0),True),(30,80,100,50))
        self.assertEqual(a.decide(1.01,Z,True),(30,30,100,50))
    def test_native_only(self):
        a=self.arb(native_only=True);a.telegraph_reserved=True
        self.assertEqual(a.decide(1.01,(100,100,100,100),True),(30,30,100,50))
    def test_combat_profile_strengths(self):
        for mode,gain in COMBAT_GAINS.items():
            for name,(label,_,seq) in PROFILES.items():
                g=GameplayMixer();g.pulse.offer(name,1,1)
                expected=tuple(min(100,round(x*(1 if label in ('counter_ready','limb_ready') else gain))) for x in seq[0][1:])
                self.assertEqual(g.motor(1,Z,mode),expected,(mode,name))
    def test_icon_and_global_reduction(self):
        g=GameplayMixer();g.telegraph.update(1,1,1);g.pulse.offer('ply.camera.shake.light',1.06,1.06)
        self.assertEqual(g.motor(1.06,Z,'mad'),(40,40,22,100))
        g.telegraph.update(.29,1.08,1.08);g.telegraph.update(.2,1.13,1.13)
        self.assertEqual(g.motor(1.15,Z,'mad')[:2],(80,80))
        g.telegraph.update_red(1.16,1.16)
        self.assertEqual(g.motor(1.17,Z,'mad')[:2],(100,100))
        a=self.arb(mode='default',custom_intensity='lowest',claim=True)
        self.assertEqual(a.decide(1.01,(40,40,22,100),True),(20,20,11,50))
    def test_live_change_and_vehicle_unchanged(self):
        g=GameplayMixer();g.pulse.offer('ply.camera.shake.light',1,1)
        self.assertEqual(g.motor(1,Z,'default'),(0,0,12,68))
        self.assertEqual(g.motor(1.001,Z,'high'),(0,0,18,100))
        g.mode(True);self.assertEqual(g.motor(1.002,(30,40,50,60),'mad'),(30,40,50,60))
    def test_settings_migration(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'settings.json';p.write_text('{"native_intensity":"mad_max_iv","custom_intensity":"low"}')
            self.assertEqual(load_settings(p),dict(native_intensity='very_high_iv',custom_intensity='low',combat_intensity='default',telegraph_intensity='high',fifth_gear_intensity='default',vehicle_intensity='default'))
if __name__=='__main__':unittest.main()
