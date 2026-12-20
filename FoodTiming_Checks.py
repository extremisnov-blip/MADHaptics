import unittest, queue, tempfile, json
from pathlib import Path
import settings_panel as prefs
from food25 import Food, CLIPS, frame, ZERO, TIMING
from FinalTest import Runtime

class TimingTests(unittest.TestCase):
    def test_all_steps(self):
        for clip,n in CLIPS.items():
            key=TIMING[n][0]
            start=(0,2000,2650,2470)[n]
            for delay in range(-1000,1001,50):
                f=Food()
                f.offsets[n]=delay
                for pos in (start-1,start,start+10,start+200,start+510,5534,6400,6870):
                    f.pose(clip,(pos+delay+.25)/1000,1)
                    self.assertEqual(f.sample(1),frame(n,pos)[1])
    def test_profiles(self):
        old={k:v for k,v in prefs.BASE.items() if k not in prefs.FOOD_DEFAULTS}
        engine=Runtime(queue.Queue()).engine
        engine.configure(prefs.read_profile(old))
        self.assertEqual(engine.food_offsets,{1:0,2:-200,3:-200})
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'settings.json'
            prefs.save(dict(old,food_canned_ms=1000,food_critter_ms=-350,food_maggots_ms=0),path)
            engine.configure(prefs.read_profile(json.loads(path.read_text())))
            self.assertEqual(engine.food_offsets,{1:1000,2:-350,3:0})
    def test_invalid(self):
        for v in (False,10,1050,-1050,'50',50.0):
            with self.assertRaises(ValueError):prefs.read_profile(dict(prefs.BASE,food_critter_ms=v))
    def test_cancel_before_delayed_start(self):
        for clip,n in CLIPS.items():
            f=Food()
            f.offsets[n]=1000
            f.pose(clip,(0,2,2.65,2.47)[n],1)
            self.assertEqual(f.sample(2),ZERO)
            self.assertEqual(f.kind,0)
