import unittest,tempfile,json
from pathlib import Path
from intensity_settings import scale_native,scale_custom,load_settings,cycle_setting,NATIVE_GAINS,CUSTOM_GAINS
from fifth_gear import FifthGearTexture
from MadMax_HapticArbiter_Capture import HapticArbiter,Vehicle,capture_tracks
Z=(0,0,0,0)
class ReleaseTuning(unittest.TestCase):
    def test_gain_options(self):
        v=(0,10,40,80)
        self.assertEqual(scale_native(v,'default'),v)
        self.assertEqual(scale_native(v,'low'),(0,12,50,100))
        self.assertEqual(scale_native(v,'high'),(0,15,60,100))
        self.assertEqual(scale_custom(v,'default'),v)
        self.assertEqual(scale_custom(v,'low'),(0,10,30,60))
        self.assertEqual(scale_custom(v,'lowest'),(0,10,20,40))
    def test_monotonic_and_no_zero_creation(self):
        for setting in CUSTOM_GAINS:
            values=[scale_custom((x,),setting)[0] for x in range(101)]
            self.assertEqual(values,sorted(values));self.assertEqual(values[0],0)
            for x,y in enumerate(values):self.assertLessEqual(y,x);self.assertEqual(bool(y),bool(x))
    def test_settings(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'settings.json';self.assertEqual(load_settings(p)['native_intensity'],'default')
            p.write_text(json.dumps({'native_intensity':'high','custom_intensity':'lowest'}));self.assertEqual(load_settings(p)['custom_intensity'],'lowest')
            p.write_text('{"native_intensity": "bad"}');self.assertEqual(load_settings(p)['native_intensity'],'default')
            self.assertEqual(cycle_setting('default',NATIVE_GAINS),'low');self.assertEqual(cycle_setting('high',NATIVE_GAINS),'default')
    def arb(self,**kwargs):
        a=HapticArbiter(origin_proxy=True,**kwargs)
        a.update(dict(type='native_request',left=32768,right=16384,count=1,live=True,fault=None,age_ms=0),1,True)
        return a
    def test_vehicle_ignores_suppressed_origin(self):
        a=self.arb();self.assertEqual(a.origin.state,'suppressed');a.driving=True
        self.assertEqual(a.decide(1.01,(0,80,40,20),True),(0,80,70,40))
        self.assertEqual(a.decide(1.02,Z,True),(0,0,50,25))
        self.assertEqual(a.decide(1.6,Z,True),Z)
        a.driving=False;self.assertEqual(a.decide(1.03,Z,False),Z)
    def test_vehicle_mixes_boosted_native_and_scaled_custom(self):
        a=self.arb(native_intensity='high',custom_intensity='lowest');a.driving=True
        self.assertEqual(a.decide(1.01,(0,80,40,20),True),(0,40,80,44))
        a.native_only=True;self.assertEqual(a.decide(1.02,(0,80,40,20),True),(0,0,75,38))
    def test_combat_silence_and_ready_with_gains(self):
        a=self.arb(native_intensity='low',custom_intensity='low')
        self.assertEqual(a.decide(1.01,Z,True),Z)
        a.ready_body_passthrough=True;self.assertEqual(a.decide(1.02,(100,100,0,0),True),(75,75,62,31))
        a.ready_body_passthrough=False;self.assertEqual(a.decide(1.03,Z,False),Z)
    def test_capture_tracks_match_gains(self):
        a=self.arb(native_intensity='high',custom_intensity='lowest');a.driving=True
        custom=(0,80,40,20)
        self.assertEqual(capture_tracks(a,1.01,custom,True),(True,(0,0,75,38),(0,40,20,10),a.decide(1.01,custom,True)))
    def test_texture_peak_and_release(self):
        f=FifthGearTexture();self.assertEqual(f.apply(1,.01,76,76,True),76);self.assertTrue(f.active)
        self.assertEqual(f.apply(5,.01,80,80,True),30)
        self.assertEqual(f.apply(8.2,.01,80,80,True),26)
        self.assertEqual(f.apply(30,.01,80,80,True),10)
        self.assertEqual(f.apply(31,.01,80,80,False),80);self.assertIsNone(f.start)
    def test_gear_shift_resets_texture(self):
        v=Vehicle();v.mode(True);v.wake_pending=False
        def drive(t,gear,rpm,n):
            output=[]
            for i in range(n):
                now=t+i*.04
                for name,val in [('rpm',rpm),('gear',gear),('contact_candidate',1)]:v.update(dict(type='state',name=name,value=val,context='car'),now)
                v.update(dict(type='input',lt=0,rt=180),now);output.append(v.motor(now))
            return output
        out=drive(1,5,1.,120);self.assertTrue(v.fifth_texture.active);self.assertEqual({x[1] for x in out[-50:]},{30})
        out=drive(6,4,1.,100);self.assertFalse(v.fifth_texture.active);self.assertEqual(out[-1][1],35)
        v.mode(False);self.assertFalse(v.fifth_texture.active);self.assertEqual(v.motor(11),Z)
if __name__=='__main__':unittest.main()
