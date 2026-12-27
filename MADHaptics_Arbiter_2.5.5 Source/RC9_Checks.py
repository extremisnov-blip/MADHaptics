import unittest
from types import SimpleNamespace
from calculated_drive import LiveRoad
from new_driving import DriveTexture
from Integration_Checks import engine,play,D
from Experimental_Checks import engine as sony,opts
import experimental_output as hw
import settings_panel as prefs

class ClimbChecks(unittest.TestCase):
    def setUp(self):
        self.tx=DriveTexture()
        self.tx.strong_climb=self.tx.calculated=self.tx.live_mode=True
        self.road=LiveRoad()
        self.car=SimpleNamespace(drive_texture=self.tx,calculated=True,drive_turbulence=False,
            drive_strong_climb=True,drive_cruise=True,rev_active=None,readings=lambda *args:[])
    def tick(self,t,g,rt=255,s=20,shift=False,lt=0):
        base=self.tx.sample(t,g,(lt,rt),s,True,shift,strength='recommended')
        return base,self.road.mix(t,self.car,base,s,True,shift,(lt,rt))
    def up(self,g,rt=255,rate=6):
        for i in range(132):
            self.tick(i*.01,g-1 if i<100 else g,rt,10+rate*i*.01,i>=100)
        return self.tick(1.32,g,rt,10+rate*1.32)
    def peak(self,g,start,rt=255):
        for i in range(1,round(self.tx.rise_seconds*100)+1):
            out=self.tick(start+i*.01,g,rt)
        return out
    def test_full_acceleration(self):
        for g in range(2,6):
            self.setUp()
            kick=self.up(g)[1][1]
            self.assertEqual(kick,42 if g==5 else 34)
            self.assertEqual(self.tx.strong_fraction,1)
            base,out=self.peak(g,1.32)
            self.assertEqual((base[1],out[1]),(kick,kick))
            self.assertEqual(self.tx.stage,'settle')
    def test_hard_launch_and_reset(self):
        self.assertEqual(self.tick(0,1)[1][1],34)
        self.assertEqual(self.peak(1,0)[1][1],34)
        self.tick(2.01,1,0)
        self.tick(2.1,1,150)
        self.assertEqual(self.tx.strong_fraction,0)
        self.assertIsNone(self.tx.climb_peak)
    def test_gentle_launch(self):
        self.tick(0,1,128)
        self.assertEqual(self.tx.strong_fraction,0)
    def test_gentle_fifth(self):
        self.up(5,128,.15)
        self.assertEqual(self.tx.strong_fraction,0)
        self.assertLess(self.peak(5,1.32,128)[1][1],15)
    def test_rapid_low_pressure(self):
        self.assertEqual(self.up(2,102)[1][1],29)
        self.assertEqual(self.peak(2,1.32,102)[1][1],29)
    def test_boost_preserves_calculated_climb(self):
        self.up(3)
        before=self.tx.climb_peak,self.tx.strong_fraction
        self.assertGreater(min(before),0)
        self.tx.boost(1.5,True)
        self.assertEqual((self.tx.climb_peak,self.tx.strong_fraction),before)
    def test_gentle_bend(self):
        self.tick(0,4,120)
        self.road.memory.seconds=60
        for i in range(1,33):self.tick(i*.01,3,90,shift=True)
        self.assertAlmostEqual(self.road.memory.seconds,51)
        for i in range(33,130):self.tick(i*.01,3,125)
        self.tick(1.3,4,130,shift=True)
        self.assertAlmostEqual(self.road.memory.seconds,43.35)
        self.tick(1.31,4,130,lt=90)
        self.assertEqual(self.road.memory.seconds,0)
    def test_hard_shift(self):
        self.tick(0,3,110)
        self.road.memory.seconds=60
        self.tick(.01,4,255,shift=True)
        self.assertEqual(self.road.memory.seconds,0)
    def test_thunderstick_shared_animations(self):
        e=engine()
        e.configure(prefs.BASE)
        play(e,D)
        e.weapon_mode='thunderstick'
        e.weapon_explicit=True
        def clip(t,n):
            play(e,'animations/characters/chumbucket/vehicle/sk015_chum_fby_vc_sigv_trunk_harpoon_'+n+'.ban',t,ctrl=n)
        clip(1.1,'equip')
        for i in range(1,7):clip(1.1+i*.3,'idle_add')
        e.mix(3.,*e.sample(3.))
        self.assertTrue(e.focused)
        clip(3.1,'fire_fwd')
        self.assertLess(e.aim_until,3.1)
        self.assertTrue(any('Thunderstick' in fx[4] for fx in e.effects))
        self.assertFalse(e.fire)
    def test_sony_and_two_motor(self):
        self.up(2)
        out=self.peak(2,1.32)[1]
        e=sony()
        e.drive.drive_texture=self.tx
        e.drive.live_mode=e.drive.calculated=True
        e.drive.trigger_gain=1.
        e.drive.gear=2
        e.road_triggers=out[:2]
        self.assertEqual(hw.Driving(opts()).frame(e,1.,out)[1],hw.trigger(12+34*1.8,True))
        a=engine()
        a.configure(prefs.BASE)
        a.hardware_channels=2
        self.assertEqual(a.project(out,'road')[3],round(.55*34))

    def test_turbulence_clock_independent(self):
        self.tx.turbulence_enabled=True
        self.up(5,128,.15)
        rise=self.tx.rise_seconds
        self.assertEqual(self.tx.strong_fraction,0.)
        for i in range(1,round((rise+3)*100)):
            self.tick(1.32+i*.01,5,128)
        self.assertIsNone(self.tx.turb_decay_at)
        self.tick(1.32+rise+3,5,128)
        self.assertIsNotNone(self.tx.turb_decay_at)

    def test_turbulence_ordinary_clock_on_reinforcement(self):
        self.tx.turbulence_enabled=True
        self.tx.turb_gear=4
        self.tx.turb_started=0
        self.tx.turb_decay_duration=2
        self.tx.body_settle=.35
        self.tx.rise_seconds=2
        self.tx.age=2.36
        self.tx.stage='settle'
        self.tx.turbulence(2.36,4,True,'recommended')
        self.assertEqual(self.tx.turb_decay_at,2.36)

    def test_first_draft_preserves_fifth(self):
        self.tx.calculated=self.car.calculated=False
        self.tick(0,5,128)
        self.assertEqual(self.tx.strong_fraction,1)
        self.assertIsNone(self.tx.climb_peak)

    def test_no_thunderstick_hold_from_passive_idle(self):
        e=engine()
        e.configure(prefs.BASE)
        play(e,D)
        e.weapon_mode='thunderstick'
        e.weapon_explicit=True
        play(e,'/chumbucket/harpoon_idle_add.ban',1.1)
        self.assertLess(e.aim_until,1.1)
        play(e,'/chumbucket/harpoon_equip.ban',1.3)
        play(e,'/chumbucket/harpoon_unequip.ban',1.6)
        self.assertLess(e.aim_until,1.6)
