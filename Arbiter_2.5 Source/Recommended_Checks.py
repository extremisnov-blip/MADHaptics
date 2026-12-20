import unittest
from new_driving import DriveTexture,GEARS,ZERO
from fifth_gear import BurnoutRelease
from MadMax_HapticArbiter_Capture import Vehicle,GEAR,BOOST
from settings_panel import BASE,read_profile,VALUES

class RecommendedChecks(unittest.TestCase):
    def tick(self,d,t,g,rt=255,lt=0,shift=False,speed=15,valid=True,strength='recommended'):
        return d.sample(t,g,(lt,rt),speed,valid,shift,strength=strength)
    def span(self,d,t,g,duration,**kw):
        for i in range(round(duration*100)):
            out=self.tick(d,t+i*.01,g,**kw)
        return t+duration,out
    def test_preset_and_kick(self):
        self.assertEqual(BASE['drive_strength'],'calculated')
        self.assertIn('recommended',VALUES['drive_strength'])
        self.assertEqual(read_profile(dict(BASE,drive_strength='recommended'))['drive_strength'],'recommended')
        self.assertEqual(self.tick(DriveTexture(),0,1),(34,34,0,29))
        v=Vehicle();v.new_driving=True;v.drive_strength='recommended';v.mode(True)
        v.pulse('gear',GEAR,0,0);self.assertEqual(v.pulses['gear'][1][0],(85,0,0,13,10))
        v.pulse('boost',BOOST,1,0);self.assertEqual(v.drive_texture.boost_levels(1.5,ZERO,'recommended')[:2],(32,32))
        self.assertEqual(v.pulses['boost'][1][0],(425,0,0,90,90))
    def test_midpoint_and_baseline(self):
        for g in range(1,5):
            d=DriveTexture();rise=GEARS[g][2]
            self.span(d,0,g,rise);out=self.tick(d,rise,g)
            self.assertEqual(out[1],round(GEARS[g][0]*.625))
            self.span(d,rise+.01,g,.34);self.tick(d,rise+.35,g)
            self.assertEqual(d.stage,'baseline')
    def test_fast_only_and_pause(self):
        d=DriveTexture();d.strong_climb=True
        t,_=self.span(d,0,1,1.0);t,_=self.span(d,t,2,.32,shift=True)
        self.tick(d,t,2);self.assertGreater(d.strong_fraction,.9);self.assertEqual(d.rise_seconds,1.5)
        self.span(d,t+.01,2,1.49);out=self.tick(d,t+1.5,2)
        self.assertEqual(out[:2],(34,34));self.assertEqual(d.stage,'settle')
        self.tick(d,t+1.51,2,rt=0);self.tick(d,t+1.52,2);self.assertEqual(d.strong_fraction,0)
        d=DriveTexture();d.strong_climb=True;t,_=self.span(d,0,1,1.0)
        self.tick(d,t,2,shift=True);self.tick(d,t+.1,2,rt=0,shift=True);self.tick(d,t+.32,2)
        self.assertEqual(d.strong_fraction,0)
    def test_fifth_memory(self):
        d=DriveTexture();self.tick(d,0,5);self.assertEqual(d.strong_fraction,1)
        self.span(d,.01,5,4.99);self.assertEqual(self.tick(d,5,5)[:2],(34,34))
        self.tick(d,5.01,5,rt=0);self.tick(d,5.02,5);self.assertEqual(d.strong_fraction,0)
        for i,g in enumerate((4,3,2,5)):self.tick(d,6+i,g)
        self.assertEqual(d.strong_fraction,0)
        self.tick(d,10,1);self.tick(d,11,5);self.assertEqual(d.strong_fraction,1)
    def test_sustained_five_second_gate(self):
        for gear in (4,5):
            d=DriveTexture();d.stage='baseline'
            for i in range(500):self.assertEqual(d.sustained_turbulence(i*.01,gear,255,True,'recommended'),(0,0))
            d.stage='calm';levels=[d.sustained_turbulence(i*.01,gear,255,True,'recommended') for i in range(500,810)]
            self.assertEqual(max(v[0] for v in levels),1 if gear==4 else 4)
            self.assertAlmostEqual(d.sustained_amount,1)
            d.sustained_turbulence(8.1,gear,229,True,'recommended')
            d.sustained_turbulence(8.6,gear,229,True,'recommended');self.assertAlmostEqual(d.sustained_amount,.5)
            self.assertEqual(d.sustained_turbulence(9.11,gear,229,True,'recommended'),(0,0))
            for i in range(500):self.assertEqual(d.sustained_turbulence(9.12+i*.01,gear,255,True,'recommended'),(0,0))
    def test_sustained_actual_sample_and_protection(self):
        d=DriveTexture();t,_=self.span(d,0,4,12)
        self.assertGreater(d.sustained_amount,0)
        self.assertEqual(self.tick(d,t,5,shift=True),ZERO);self.assertEqual(d.sustained_amount,0)
        d.stage='calm';d.sustained_since=t-10;d.sustained_gear=5
        d.sustained_turbulence(t,5,255,True,'recommended');self.assertEqual(d.sustained_amount,1)
        d.clear_aux();self.assertEqual(d.sustained_amount,0)
    def test_stationary_tail_handover(self):
        d=BurnoutRelease();d.active((60,60,20,20),0,'burnout');d.active((70,70,20,20),1,'burnout')
        d.active((10,10,0,0),1.1,'stationary');self.assertEqual(d.value(1.1),(70,70,20,20))
        d.active((10,10,0,0),1.2,'stationary');self.assertGreater(d.value(1.2)[0],10)
        d.release(1.3);self.assertEqual(d.value(1.3),(10,10,0,0));self.assertEqual(d.value(1.56),ZERO)
        d.active((50,50,20,20),2,'burnout');d.release(2.1);self.assertGreater(d.value(2.15)[0],0)
        d.active((40,40,20,20),2.16,'burnout');self.assertEqual(d.value(2.16),ZERO)
    def test_integrated_release_paths(self):
        for lt,rt in [(0,0),(255,0),(0,255)]:
            v=Vehicle(speed_feedback=True);v.new_driving=True;v.drive_strength='recommended';v.mode(True)
            def feed(t,l,r):
                for n,x in [('gear',1),('rpm',.7),('contact_candidate',1)]:v.update(dict(type='state',name=n,value=x,context='car'),t)
                v.update(dict(type='motion_speed_candidate',context='car',value=0),t);v.update(dict(type='input',lt=l,rt=r),t)
                return v.motor(t)
            for i in range(100):feed(i*.01,255,255)
            self.assertIsNotNone(v.rev_active)
            feed(1,lt,rt)
            self.assertIsNotNone(v.burnout_release.start,(lt,rt))
            self.assertGreater(v.burnout_release.value(1.01)[0],0)
    def test_stationary_tap(self):
        v=Vehicle(speed_feedback=True);v.new_driving=True;v.drive_strength='recommended';v.mode(True)
        def feed(t,rt):
            for n,x in [('gear',1),('rpm',.6),('contact_candidate',1)]:v.update(dict(type='state',name=n,value=x,context='car'),t)
            v.update(dict(type='motion_speed_candidate',context='car',value=0),t);v.update(dict(type='input',lt=0,rt=rt),t)
            return v.motor(t)
        for i in range(50):feed(i*.01,0)
        for i in range(10):feed(.5+i*.01,255)
        feed(.6,0);self.assertIsNotNone(v.burnout_release.start);self.assertGreater(v.burnout_release.value(.61)[1],0)
        self.assertEqual(v.burnout_release.value(.86),ZERO)
