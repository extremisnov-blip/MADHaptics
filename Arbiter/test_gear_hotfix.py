import unittest
from fifth_gear import FifthGearTexture
from MadMax_HapticArbiter_Capture import Vehicle, HapticArbiter, GameplayMixer

class GearHotfix(unittest.TestCase):
    def step(self,f,t,level=80,eligible=True,**kw):
        return f.apply(t,.02,level,level,eligible,'conservative',**kw)
    def test_four_five_never_restores_full(self):
        f=FifthGearTexture();self.assertEqual(self.step(f,0),80)
        for i in range(1,6):
            self.step(f,i*2,50,False,in_fifth=False)
            self.step(f,i*2+.1);self.assertEqual(f.conservative_kind,'quiet')
            self.assertLessEqual(self.step(f,i*2+.7),20)
        self.assertFalse(f.high_available)
    def test_dropout_and_air_do_not_rearm(self):
        f=FifthGearTexture();self.step(f,0)
        self.step(f,1,0,False,in_fifth=True,observed_rpm=False);f.interrupt()
        self.step(f,5.5);self.assertEqual(f.conservative_start,0)
        f.suspend();self.step(f,7);self.assertEqual(f.conservative_kind,'quiet')
    def test_first_climb_requires_real_rise(self):
        f=FifthGearTexture();self.step(f,0);self.step(f,1,40,False,in_fifth=False)
        f.observe_first(1.1,.8,True);self.assertFalse(f.high_available)
        f.observe_first(1.2,.3,True);f.observe_first(1.3,.9,False);self.assertFalse(f.high_available)
        f.observe_first(1.4,.4,True);f.observe_first(1.5,.7,True);self.assertTrue(f.high_available)
        self.assertEqual(self.step(f,2),80);self.assertFalse(f.high_available)
    def test_quiet_four_seconds_and_decay(self):
        f=FifthGearTexture();self.step(f,0);self.step(f,1,50,False,in_fifth=False);self.step(f,2)
        self.assertEqual(self.step(f,2.6),20)
        self.assertTrue(all(self.step(f,3+i*.01)==10 for i in range(400)))
        for t,expected in [(7,10),(8,8),(9,6),(9.5,5),(20,5)]:self.assertEqual(self.step(f,t),expected)
    def test_real_vehicle_first_gear_climb(self):
        v=Vehicle();v.mode(True);v.wake_pending=False;v.fifth_gear_intensity='conservative'
        def drive(start,gear,rpm,n=60):
            for i in range(n):
                t=start+i*.02
                for name,value in [('gear',gear),('rpm',rpm(i) if callable(rpm) else rpm),('contact_candidate',1)]:
                    v.update(dict(type='state',name=name,value=value,context='car'),t)
                v.update(dict(type='input',lt=0,rt=180),t);v.motor(t)
        drive(1,5,1.);self.assertFalse(v.fifth_texture.high_available)
        drive(3,4,1.);drive(5,5,1.);self.assertEqual(v.fifth_texture.conservative_kind,'quiet')
        drive(7,1,.8);self.assertFalse(v.fifth_texture.high_available)
        drive(9,1,.3);drive(11,1,lambda i:.3+i*.012);self.assertTrue(v.fifth_texture.high_available)
        drive(13,5,1.);self.assertEqual(v.fifth_texture.conservative_kind,'full')
        v.mode(False);v.mode(True);self.assertTrue(v.fifth_texture.high_available)
    def test_native_accent_is_max_not_sum_and_combat_is_separate(self):
        a=HapticArbiter(native_intensity='very_high',combat_intensity='mad');a.driving=True
        a.update(dict(type='native_request',left=32768,right=0,count=1,live=True,fault=None,age_ms=0),1,True,True)
        self.assertEqual(a.decide(1.01,(0,10,0,0),True),(30,30,100,0))
        self.assertEqual(a.decide(1.01,(0,80,0,0),True),(30,80,100,0))
        g=GameplayMixer();g.mode(True);self.assertEqual(g.motor(1,(0,20,0,0),'mad'),(0,20,0,0))
if __name__=='__main__':unittest.main()
