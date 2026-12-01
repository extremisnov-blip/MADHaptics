import unittest
from fifth_gear import FifthGearTexture,BurnoutRelease
from intensity_settings import DEFAULTS,validate,scale_vehicle
from MadMax_HapticArbiter_Capture import Vehicle,HapticArbiter,GameplayMixer,custom_claim
from observation import snapshot
from replay import recompute

class VehicleRevision(unittest.TestCase):
    def test_fourth_independent_and_floor(self):
        f=FifthGearTexture(4);g=FifthGearTexture()
        self.assertEqual(f.apply(0,.01,45,45,True),45);self.assertTrue(g.high_available)
        self.assertEqual(f.apply(30,.01,45,45,True),4)
        f.apply(31,.01,0,0,False);self.assertEqual(f.apply(32,.01,45,45,True),0)
        self.assertEqual(f.apply(32.6,.01,45,45,True),15);self.assertEqual(f.apply(33,.01,45,45,True),8)
        self.assertEqual(f.apply(40,.01,45,45,True),4)
        f.observe_first(41,.4,True);f.observe_first(41.5,.7,True);self.assertTrue(f.high_available)
    def test_burnout_tail_monotonic(self):
        b=BurnoutRelease();b.active((70,70,100,50));b.release(1.)
        self.assertEqual(b.value(1.),(70,70,100,50));self.assertTrue(all(abs(a-b)<=1 for a,b in zip(b.value(1.6),(18,18,25,13))))
        b.release(1.7);self.assertTrue(all(x<20 for x in b.value(1.9)))
        self.assertEqual(b.value(2.21),(0,0,0,0))
    def test_burnout_restarts_and_live_release(self):
        v=Vehicle();v.mode(True);v.wake_pending=False
        def step(t,lt,rt,gear=1,contact=1):
            for name,value in [('gear',gear),('rpm',.85),('contact_candidate',contact)]:v.update(dict(type='state',name=name,value=value,context='car'),t)
            v.update(dict(type='input',lt=lt,rt=rt),t);return v.motor(t)
        for i in range(50):out=step(1+i*.02,255,255)
        self.assertIsNotNone(v.rev_active);self.assertGreaterEqual(min(out),50)
        out=step(2,0,0);self.assertIsNone(v.rev_active);self.assertGreater(min(out),0)
        out=step(2.2,0,255);self.assertGreater(out[0],0)
        step(2.3,255,255);self.assertIsNone(v.burnout_release.start)
        for i in range(30):out=step(2.32+i*.02,255,255)
        self.assertIsNotNone(v.rev_active);self.assertGreaterEqual(min(out),50)
        step(3,0,0);out=step(3.02,0,0,contact=0);self.assertEqual(out,(0,0,0,0));self.assertIsNone(v.burnout_release.start)
        v.mode(False);self.assertEqual(v.motor(3.1),(0,0,0,0))
    def test_vehicle_gain_and_native_independence(self):
        for key,expected in [('default',(40,80,20,100)),('low',(30,60,15,75)),('high',(50,100,25,100)),('off',(0,0,0,0))]:
            self.assertEqual(scale_vehicle((40,80,20,100),key),expected)
            a=HapticArbiter(vehicle_intensity=key,native_intensity='very_high');a.driving=True
            a.update(dict(type='native_request',left=32768,right=0,count=1,live=True,fault=None,age_ms=0),1)
            self.assertEqual(a.custom_levels((40,80,20,100)),expected)
            if key=='off':self.assertEqual(a.decide(1.01,(40,80,20,100),True),(30,30,100,0))
            a.driving=False;self.assertEqual(a.custom_levels((40,80,20,100)),(40,80,20,100))
        self.assertEqual(validate({'schema':1})['vehicle_intensity'],'default')
    def test_replay_matches_live_for_all_vehicle_gains(self):
        for key in ('default','low','high','off'):
            v=Vehicle();v.mode(True);v.wake_pending=False;g=GameplayMixer();g.mode(True)
            a=HapticArbiter(vehicle_intensity=key,custom_intensity='low',native_intensity='very_high');a.driving=True
            for i in range(500):
                t=1+i*.02;gear=4 if i<250 else 5
                for name,value in [('gear',gear),('rpm',.9),('contact_candidate',1)]:v.update(dict(type='state',name=name,value=value,context='car'),t)
                v.update(dict(type='input',lt=0,rt=255),t);a.update(dict(type='native_request',left=32768 if i%20<10 else 0,right=0,count=i+1,live=True,fault=None,age_ms=0),t)
                custom=g.motor(t,v.motor(t));claim=custom_claim(t,custom,g,v);out=a.decide(t,custom,claim)
                row=snapshot(t,a,g,v,custom,claim,out,None);_,cu,hy=recompute(row,row['settings'])
                self.assertEqual(cu,row['custom']);self.assertEqual(hy,row['hybrid'])
if __name__=='__main__':unittest.main()
