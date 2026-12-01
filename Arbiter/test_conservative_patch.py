import unittest
from fifth_gear import FifthGearTexture
from MadMax_HapticArbiter_Capture import Vehicle
class ConservativePatch(unittest.TestCase):
    def test_fixed_deadline_under_motion(self):
        f=FifthGearTexture()
        for i in range(1601):
            t=i/100;level=74+i%7;got=f.apply(t,.01,level,level,True,'conservative')
            if i>=1270:self.assertEqual(got,5)
        self.assertEqual(f.start,0);self.assertFalse(f.high_available)
    def test_subpeak_climb_also_settles(self):
        f=FifthGearTexture()
        for t,expected in [(0,50),(4,20),(5.2,20),(6.2,18),(10.2,10),(12.7,5),(30,5)]:
            self.assertEqual(f.apply(t,.01,50,50,True,'conservative'),expected)
    def test_dropout_and_no_automatic_rearm(self):
        f=FifthGearTexture();f.apply(0,.01,80,80,True,'conservative')
        self.assertEqual(f.apply(15,.01,80,80,True,'conservative'),5)
        f.interrupt();self.assertEqual(f.apply(16,.01,0,0,False,'conservative',in_fifth=True),0)
        for t,v in [(17,60),(18,60),(19,80),(20,80)]:self.assertEqual(f.apply(t,.01,v,v,True,'conservative'),5)
        self.assertEqual(f.kind,'full');self.assertEqual(f.start,0)
        f.apply(21,.01,50,50,False,'conservative',in_fifth=False)
        self.assertEqual(f.apply(22,.01,80,80,True,'conservative'),0)
        self.assertEqual(f.apply(22.6,.01,80,80,True,'conservative'),20)
        self.assertEqual(f.kind,'quiet')
    def test_vehicle_continuous_rpm_changes(self):
        v=Vehicle();v.mode(True);v.wake_pending=False;v.fifth_gear_intensity='conservative'
        def step(t,gear,rpm):
            for name,val in [('gear',gear),('rpm',rpm),('contact_candidate',1)]:v.update(dict(type='state',name=name,value=val,context='car'),t)
            v.update(dict(type='input',lt=0,rt=180),t);return v.motor(t)
        frames=[step(1+i*.02,5,.83+.16*(i%60)/59) for i in range(800)]
        self.assertGreater(max(f[1] for f in frames[:100]),20)
        self.assertTrue(all(f[1]==5 for f in frames[-50:]))
        for i in range(100):step(18+i*.02,4,1.)
        self.assertIsNone(v.fifth_texture.start)
        frames=[step(21+i*.02,5,1.) for i in range(200)]
        self.assertLessEqual(max(f[1] for f in frames[30:]),20);self.assertEqual(v.fifth_texture.kind,'quiet')
if __name__=='__main__':unittest.main()
