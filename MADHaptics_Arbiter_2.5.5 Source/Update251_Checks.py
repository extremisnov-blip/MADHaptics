import unittest,json,tempfile
from pathlib import Path
from types import SimpleNamespace
import FinalTest,settings_panel as prefs, food25 as food, asi_config, languages,desktop
from Integration_Checks import engine,play,frame
from stealth_trial import Stealth
from new_driving import DriveTexture
from calculated_drive import LiveRoad
import RC9_Checks
def driving():
    x=RC9_Checks.ClimbChecks()
    x.setUp()
    return x

class Update(unittest.TestCase):
    def test_new_schedule(self):
        self.assertEqual(food.frame(1,2500)[1],(0,10,0,0))
        self.assertEqual(food.frame(1,4600)[1],(0,10,0,0))
        for n,start,end in [(1,3200,4000),(1,5200,5800),(2,3500,4200),(2,5500,6336)]:
            self.assertTrue(all(food.frame(n,t)[1]==(0,0,3,0) for t in range(start,end)))
            self.assertEqual(food.frame(n,end)[1],food.ZERO)
        self.assertEqual(food.frame(1,6100)[1],(0,3,0,0))
        self.assertEqual(food.frame(3,3800)[0],'Fade')
        self.assertEqual(food.frame(3,4800)[1],food.ZERO)
        self.assertEqual(len(food.bugs),3963)
    def test_backward_compatibility(self):
        d=prefs.public(prefs.BASE)
        del d['strong_rpm'],d['top_pressure']
        d.update(version='2.5',food_maggots_ms=-200,food_critter_ms=-350,food_bite_1_ms=-100)
        a=prefs.read_profile(d)
        self.assertEqual((a['food_maggots_ms'],a['food_critter_ms'],a['food_bite_1_ms']),(0,-350,-100))
        self.assertTrue(a['strong_rpm'] and a['top_pressure'])
    def test_export(self):
        with tempfile.TemporaryDirectory() as folder:
            d=dict(prefs.BASE,strong_rpm=False,top_pressure=True,food_critter_ms=-200,food_bite_2_ms=10)
            asi_config.export(Path(folder)/'MADHaptics.ini',d)
            self.assertEqual(asi_config.launch_profile(folder),d)
        schema=json.loads(Path('ASI-schema.json').read_text())
        self.assertEqual({k:v['default'] for k,v in schema.items()},prefs.public(prefs.BASE))
    def test_packs(self):
        for p in languages.PACKS.values():
            for k in ('food_help','Strong RPM kicks','Stronger Top Speed Pressure',desktop.HELP['strong_rpm'],desktop.HELP['top_pressure']):
                self.assertTrue(p['strings'][k])
    def test_slow_full_throttle(self):
        for g in range(2,6):
            for rt in (230,255):
                x=driving()
                x.tx.strong_rpm=True
                result=x.up(g,rt,0)
                self.assertEqual(result[1][1],42 if g==5 else 34)
                self.assertEqual(x.tx.climb_peak,result[1][1])
                self.assertEqual(x.tx.strong_fraction,1.)
    def test_interval_floor(self):
        x=DriveTexture()
        x.pedal.scale=.6
        self.assertAlmostEqual(x.shift_target(3,255),16.8)
        x.strong_rpm=True
        self.assertEqual(x.shift_target(3,255),34)
        self.assertAlmostEqual(x.shift_target(3,150),16.8)
    def test_modes(self):
        for mode in prefs.FEELS:
            e=engine(**prefs.select(prefs.BASE.copy(),mode))
            self.assertEqual(e.drive.strong_rpm,mode=='intended2')
            self.assertEqual(e.drive.top_pressure,mode=='intended2')
    def test_top_speed_independence(self):
        for body in (False,True):
            for extra in (False,True):
                x=driving()
                x.car.drive_cruise=False
                x.car.top_pressure=extra
                x.car.drive_turbulence=body
                x.tx.effective_gear=5
                x.tx.stage='baseline'
                x.car.readings=lambda k,t:[.4] if k=="rpm" else []
                x.road.cap=20
                x.road.high=5
                def at(t,s=20):
                    return x.road.mix(t,x.car,food.ZERO,s,True,False,(0,220))
                for i in range(401):out=at(i/100)
                self.assertLess(out[1],8)
                for i in range(401,451):out=at(i/100)
                self.assertEqual(out[2]>0,body)
                self.assertEqual(out[1]>=8,extra)
                if extra:self.assertEqual((out[1],at(4.525)[1]),(8,11))
                at(4.55,10)
                self.assertIsNone(x.road.top_since)
    def test_stealth(self):
        for native in (True,False):
            s=Stealth()
            note=lambda *a,**kw:None
            for i in range(21):
                t=i/10
                s.pose('sk012_mmax_fby_cu_attack_stealth_strangle_start',t,note)
                if i==18 and native:s.native(t,30000,note)
                v=s.sample(t,SimpleNamespace(td=lambda x:x))
            self.assertEqual(s.snap,1.8 if native else 2.)
            s.cue('foley_spec_att_strangle_back_end_neckbreak',2.1,note)
            self.assertEqual(s.snap,1.8 if native else 2.)
        s=Stealth()
        s.pose('sk012_mmax_fby_cu_attack_stealth_strangle_start',0,note)
        self.assertEqual(s.sample(2,None),food.ZERO)
    def test_armed_timer(self):
        e=engine()
        p='animations/characters/mmax/combat/armed/sk012_mmax_fby_ca_2h_brutality_critical_necksnap_back_start.ban'
        for i in range(19):
            play(e,p,1+i/10,i/10)
            frame(e,1+i/10+.001)
        self.assertEqual(e.grand['hits'],1)
        self.assertEqual(frame(e,2.81),(30,30,100,100))
