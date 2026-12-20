import unittest
from types import SimpleNamespace
from calculated_drive import CruiseMemory
from integration import Engine,ZERO
import settings_panel as prefs

class Adaptive(unittest.TestCase):
    def setUp(self):
        self.memory=CruiseMemory()
        self.tx=SimpleNamespace(kick_at=None,boost_at=None,feather_level=0,stage='baseline',pedal=SimpleNamespace(samples=[],moving=False))

    def run_for(self,seconds,rt=155,rate=0,load=.44,rpm=.5):
        for i in range(round(seconds*100)):
            reduction=self.memory.update(.01,self.tx,22,rate,rt,load,rpm,rt/255)
        return 1-reduction

    def test_curve(self):
        previous=0
        for t,level in ((3,1),(5,.85),(10,.7),(20,.55),(40,.4),(60,.3),(70,.3)):
            self.assertAlmostEqual(self.run_for(t-previous),level,places=4)
            previous=t

    def test_bend_and_aggression(self):
        self.run_for(60)
        self.assertEqual(self.run_for(.5,rt=0),1)
        self.assertAlmostEqual(self.memory.seconds,60)
        self.assertAlmostEqual(self.run_for(2),.3)
        self.run_for(2.2,rt=240,rate=4)
        self.assertEqual(self.memory.seconds,0)

    def test_load(self):
        self.run_for(50)
        self.assertGreater(self.run_for(2,rt=210,load=.95,rpm=.8),.95)
        self.assertLess(self.run_for(3),.4)
        self.assertLess(self.run_for(3,load=None,rpm=None),.4)

    def test_events(self):
        self.run_for(60)
        for key,value,reset in [('kick_at',2,None),('feather_level',30,0),('boost_at',1,None),('stage','climb','baseline')]:
            setattr(self.tx,key,value)
            self.assertEqual(self.run_for(.1),1)
            setattr(self.tx,key,reset)
            self.assertAlmostEqual(self.run_for(2),.3)

    def test_profiles(self):
        self.assertEqual(prefs.LABELS['driving_feel'],('Legacy','Intended 0.5','Intended'))
        for feel in prefs.FEELS:
            cfg=prefs.select(dict(prefs.BASE),feel)
            self.assertEqual(prefs.feel(prefs.read_profile(prefs.public(cfg))),feel)
        self.assertEqual(prefs.feel(prefs.BASE),'intended2')

    def test_preset_outputs(self):
        for strength,gain in zip(prefs.VALUES['trigger_strength'],(.5,.75,1,1.5,2)):
            e=Engine(lambda *a,**kw:None)
            e.configure(dict(prefs.BASE,trigger_strength=strength))
            e._position('driver',1,'telemetry')
            for v in (8,18,23,28,32,34,40,42,90):
                e.drive.motor=lambda t:(v,v,10,12)
                out,_=e.mix(2,ZERO,False)
                self.assertEqual(out,(min(100,round(gain*v)),)*2+(10,12))
