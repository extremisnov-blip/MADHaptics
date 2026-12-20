"""Tests for the field-test refinement pass, without Windows/hardware access."""
import unittest
from new_driving import DriveTexture, KICK, KICK_TIME, GAINS, COAST, scale, BOOST_HOLD, BOOST_FADE, ZERO
from MadMax_HapticArbiter_Capture import Vehicle, BOOST, WAKE, ENTRY_ROAR, GEAR
from integration import Engine
from settings_panel import BASE, read_profile

class RefinementChecks(unittest.TestCase):
    def tick(self,d,t,g,rt=255,lt=0,speed=12,shift=False,valid=True):
        return d.sample(t,g,(lt,rt),speed,valid,shift)
    def span(self,d,start,end,g,**kw):
        for i in range(round((end-start)*100)):
            self.tick(d,start+i*.01,g,**kw)
    def test_intended_is_previous_lowest(self):
        self.assertEqual(GAINS['default'],.5)
        for g,expected in [(1,2),(2,2),(3,4),(4,5),(5,8)]:
            d=DriveTexture();self.span(d,0,{1:2,2:2.5,3:3,4:3,5:5}[g]+.01,g)
            self.assertEqual(max(self.tick(d,{1:2,2:2.5,3:3,4:3,5:5}[g]+.025+i*.01,g)[1] for i in range(10)),expected)
    def test_kick_on_all_genuine_climbs(self):
        for g,peak in KICK.items():
            d=DriveTexture();self.assertEqual(self.tick(d,0,g)[1],round(peak))
            self.assertEqual(self.tick(d,.05,g)[1],round(peak))
            self.assertEqual(self.tick(d,.095,g)[1],round(peak));self.assertLess(self.tick(d,.245,g)[1],round(peak))
            self.span(d,.10,.4,g);self.tick(d,.40,g,rt=0)
            self.assertEqual(self.tick(d,.41,g)[1],round(peak))
    def test_downshift_no_kick_with_or_without_pause(self):
        for pause in (False,True):
            d=DriveTexture();self.span(d,0,1,4)
            if pause:
                for i in range(22):self.assertEqual(self.tick(d,1+i*.01,3,shift=True),ZERO)
            self.assertEqual(self.tick(d,1.22 if pause else 1.,3)[1],0)
            self.assertIsNone(d.kick_at)
            self.assertEqual(d.stage,'climb')
    def test_downshift_coast_then_new_acceleration(self):
        d=DriveTexture();self.span(d,0,1,4)
        self.span(d,1,1.22,3,rt=0,shift=True)
        self.tick(d,1.22,3,rt=0)
        self.assertEqual(self.tick(d,1.5,3)[1],round(KICK[3]))
    def test_upshift_respects_pause_then_kick(self):
        d=DriveTexture();self.span(d,0,1.2,1)
        self.span(d,1.2,1.42,2,shift=True)
        self.assertEqual(self.tick(d,1.42,2)[1],round(KICK[2]));self.assertEqual(d.rise_seconds,1.5)
    def test_coast_transfer_and_stop(self):
        d=DriveTexture();self.assertEqual(self.tick(d,0,5,rt=0),(1,2,0,0))
        self.assertEqual(self.tick(d,1.99,5,rt=0),(1,2,0,0))
        self.assertEqual(self.tick(d,4.,5,rt=0),(0,0,2,0))
        self.assertEqual(self.tick(d,7.,5,rt=0),(0,0,0,1))
        self.assertEqual(self.tick(d,7.01,5,rt=0,speed=0),ZERO)
        self.assertIsNone(d.coast_at)
    def test_coast_transfer_survives_downshifts_but_not_brake(self):
        d=DriveTexture();self.tick(d,0,5,rt=0)
        self.span(d,2,2.22,4,rt=0,shift=True)
        self.assertEqual(self.tick(d,4.1,3,rt=0),(0,0,2,0))
        self.assertEqual(self.tick(d,4.2,3,rt=0,lt=255),(1,2,0,0));self.assertIsNone(d.coast_at)
        self.assertEqual(self.tick(d,4.3,3,rt=0),(1,2,0,0))
    def test_short_release_preserves_trigger_hum_and_kick(self):
        d=DriveTexture();self.span(d,0,1,3)
        for i in range(15):self.assertEqual(self.tick(d,1+i*.01,3,rt=0),(1,2,0,0))
        self.assertEqual(self.tick(d,1.15,3)[1],round(KICK[3]));self.assertIsNone(d.coast_at)
    def test_turbulence_sendoff(self):
        d=DriveTexture();self.tick(d,-.33,3);self.tick(d,-.32,4,shift=True);self.span(d,0,3,4)
        self.assertEqual(self.tick(d,3.,4)[2:],(1,1))
        self.assertEqual(d.turb_decay_duration,2.)
        self.assertEqual(self.tick(d,5.01,4)[2:],(0,0))
    def test_interrupted_turbulence_cuts_on_shift(self):
        d=DriveTexture();self.tick(d,-.33,3);self.tick(d,-.32,4,shift=True);self.span(d,0,1.3,4)
        self.assertIsNotNone(d.turb_gear)
        self.span(d,1.31,1.63,5,shift=True)
        self.assertIsNone(d.turb_gear)
        self.tick(d,1.63,5)
        self.assertEqual(d.turb_gear,5)
        self.assertEqual(self.tick(d,1.64,5,valid=False),ZERO);self.assertEqual(d.turb_level,0)
    def test_boost_lock_does_not_extend_either_pulse(self):
        v=Vehicle();v.new_driving=True;v.mode(True)
        self.assertTrue(v.pulse('boost',BOOST,0,0))
        for t in (.65,1.5,2.29,2.5,2.99):
            self.assertFalse(v.pulse('boost',BOOST,t,0));self.assertEqual(v.pulses['boost'][0],0);self.assertEqual(v.drive_texture.boost_at,0)
        self.assertTrue(v.pulse('boost',BOOST,3.01,0))
        self.assertEqual(v.drive_texture.boost_at,3.01)
    def test_boost_exact_envelope(self):
        d=DriveTexture();d.boost(0);base=(1,3,0,0)
        for t in (0,.4,.799):self.assertEqual(d.boost_levels(t,base,'default')[:2],(18,18))
        self.assertEqual(d.boost_levels(1.55,base,'default')[:2],(10,10))
        self.assertEqual(d.boost_levels(2.301,base,'default'),base)
    def test_entry_wake_strength_and_idle_ownership(self):
        v=Vehicle(speed_feedback=True);v.new_driving=True;v.update(dict(type='mode',driving=True,bootstrap=True),0)
        v.pulse('wake',WAKE,0,0);v.pulse('entry_roar',ENTRY_ROAR,0,0)
        for i in range(25):
            t=i*.01
            for name,x in [('gear',1),('rpm',.3),('contact_candidate',1)]:v.update(dict(type='state',name=name,value=x,context='car'),t)
            v.update(dict(type='motion_speed_candidate',context='car',value=0),t);v.update(dict(type='input',lt=0,rt=0),t)
            result=v.motor(t)
            self.assertLessEqual(result[2],31);self.assertLessEqual(result[3],23)
        v.update(dict(type='input',lt=0,rt=255),.25);v.motor(.25)
        self.assertNotIn('entry_roar',v.pulses);self.assertNotIn('wake',v.pulses)
    def test_harpoon_anim_does_not_extend_completed_effect(self):
        e=Engine(lambda *a,**kw:None);e.configure(read_profile(BASE));e._position('driver',0,'telemetry')
        e.focus_until=-1e9
        for name in ('harpoon_fire_foo','harpoon_reelin','harpoon_retract','harpoon_reload','harpoon_idle'):
            e.anim({'clip_paths':['/chumbucket/'+name]},1.)
            self.assertLess(e.focus_until,1.)
        e.anim({'clip_paths':['/chumbucket/harpoon_equip']},2.)
        self.assertGreater(e.aim_until,2.)

if __name__=='__main__':unittest.main()
