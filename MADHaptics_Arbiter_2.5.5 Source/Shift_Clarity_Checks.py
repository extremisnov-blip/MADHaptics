import unittest
from new_driving import DriveTexture,GEARS,ZERO
from MadMax_HapticArbiter_Capture import Vehicle,GEAR,BOOST
from settings_panel import BASE,read_profile
from integration import Engine

class ShiftClarityChecks(unittest.TestCase):
    def tick(self,d,t,g,rt=255,shift=False,speed=15,valid=True,strength='high'):
        return d.sample(t,g,(0,rt),speed,valid,shift,strength=strength)
    def test_kick_pair_and_fade(self):
        for g in GEARS:
            d=DriveTexture();vals=[self.tick(d,i*.005,g) for i in range(81)]
            self.assertTrue(all(v==(40,40,0,35) for v in vals[:19]))
            self.assertTrue(all(a[3]>=b[3] for a,b in zip(vals,vals[1:])))
            self.assertEqual(vals[-1][3],0)
            self.assertLess(vals[-1][1],vals[30][1])
    def test_strong_climb_and_unchanged_baseline(self):
        # Ordinary climbs no longer qualify just because the toggle is enabled.
        for strength in ('default','high','very_high'):
            for g,(_,_,rise,_) in GEARS.items():
                d=DriveTexture();d.strong_climb=True;normal=DriveTexture()
                for i in range(round((rise+3)*100)+1):
                    t=i*.01;out=self.tick(d,t,g,strength=strength);reference=self.tick(normal,t,g,strength=strength)
                    self.assertEqual(out,reference)
    def test_toggle_roundtrip(self):
        e=Engine(lambda *a,**k:None);self.assertEqual(BASE['drive_strong_climb'],'on')
        e.configure(read_profile(dict(BASE,drive_strong_climb='on')));self.assertTrue(e.drive.drive_strong_climb)
        e.configure(read_profile(dict(BASE,drive_strong_climb='off')));self.assertFalse(e.drive.drive_strong_climb)
    def test_turbulence_requires_upshift_and_pause(self):
        d=DriveTexture();self.tick(d,0,5)
        self.assertIsNone(d.turb_gear)
        for t in (.4,.5):self.tick(d,t,4,shift=True)
        for t,rt in ((.73,255),(.8,0),(1,255),(1.5,255)):
            self.tick(d,t,4,rt=rt);self.assertIsNone(d.turb_gear)
        self.tick(d,1.6,5,shift=True);self.assertIsNone(d.turb_gear)
        for i in range(1,32):self.assertEqual(self.tick(d,1.6+i*.01,5,shift=True),ZERO)
        self.tick(d,1.92,5);self.assertEqual(d.turb_gear,5)
    def feed(self,e,t,g=4):
        v=e.drive
        for n,x in [('gear',g),('rpm',.7),('contact_candidate',1)]:v.update(dict(type='state',name=n,value=x,context='car'),t)
        v.update(dict(type='motion_speed_candidate',context='car',value=15),t);v.update(dict(type='input',lt=0,rt=255),t)
    def engine(self):
        e=Engine(lambda *a,**k:None);e.configure(read_profile(dict(BASE,drive_strength='high')));e._position('driver',0,'telemetry');e.native_enabled=True
        for i in range(50):
            t=i*.01;self.feed(e,t);e.mix(t,*e.sample(t))
        return e
    def test_boost_over_shift_with_native(self):
        e=self.engine();e.drive.pulse('boost',BOOST,.5,0);e.drive.pulse('gear',GEAR,.5,0)
        for i in range(32):
            t=.5+i*.01;self.feed(e,t);e.native(65535,65535,t);out,_=e.mix(t,*e.sample(t))
            self.assertEqual(out,(27,27,90,90))
            self.assertNotIn('gear',e.drive.pulses)
    def test_boost_owns_its_channels_during_vehicle_weapon_gaps(self):
        for name in ('Harpoon equip','Harpoon fire','Audio retract · test','Vehicle shotgun test'):
            e=self.engine();e.effect(.5,name,.5,lambda a:(0,0,0,12) if a<.05 else ZERO,90)
            e.effect(.5,'Other vehicle effect',.5,lambda a:(88,88,88,88),99)
            e.drive.pulse('boost',BOOST,.5,0);e.drive.pulse('gear',GEAR,.5,0)
            self.feed(e,.51);e.native(65535,65535,.51)
            self.assertEqual(e.mix(.51,*e.sample(.51))[0],(27,27,90,90))
            self.feed(e,.56);self.assertEqual(e.mix(.56,*e.sample(.56))[0],(27,27,90,90))
            e.drive.pulse('collision',[(200,0,0,33,44)],.6,0);self.feed(e,.61)
            self.assertEqual(e.mix(.61,*e.sample(.61))[0],(27,27,90,90))
            e.blast_end=.9;e.native(65535,65535,.62);self.feed(e,.62)
            self.assertEqual(e.mix(.62,*e.sample(.62))[0],(27,27,100,100))
    def test_boost_envelope_releases_to_underlying_effects(self):
        e=self.engine();e.fire={'start':.5,'until':1.75};e.drive.pulse('boost',BOOST,.5,0)
        self.feed(e,.51);self.assertEqual(e.mix(.51,*e.sample(.51))[0],(27,27,100,90))
        self.feed(e,1.31);self.assertEqual(e.mix(1.31,*e.sample(1.31))[0],(27,27,100,0))
        self.feed(e,1.91);e.mix(1.91,*e.sample(1.91));self.assertIsNone(e.drive.drive_texture.boost_at)
    def test_real_gear_gap_still_uses_pause(self):
        v=Vehicle(speed_feedback=True);v.new_driving=True;v.drive_strength='high';v.mode(True);v.traversal=True
        for i in range(25):
            t=i*.01;v.update(dict(type='state',name='gear',value=5,context='car'),t);v.update_gear(t)
        self.assertEqual(v.gear,5);v.update_gear(1);self.assertIsNone(v.gear)
        for i in range(25):
            t=1+i*.01;v.update(dict(type='state',name='gear',value=4,context='car'),t);v.update_gear(t)
        self.assertEqual(v.gear,4);self.assertIn('gear',v.pulses);self.assertEqual(sum(x[0] for x in v.pulses['gear'][1]),320)
