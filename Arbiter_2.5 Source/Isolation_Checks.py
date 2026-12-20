import unittest
from new_driving import DriveTexture, ZERO
from integration import Engine
from settings_panel import BASE,read_profile
from MadMax_HapticArbiter_Capture import Vehicle,GEAR,BOOST

class IsolationChecks(unittest.TestCase):
    def tick(self,d,t,g,rt=220,speed=20,valid=True,shift=False,lt=0):
        return d.sample(t,g,(lt,rt),speed,valid,shift,strength='high')
    def test_downshift_speed_recovery_does_not_rearm(self):
        for g in (1,2,4):
            d=DriveTexture();self.tick(d,0,g+1)
            self.tick(d,.2,g,shift=True);self.tick(d,.43,g)
            for t,v in [(.45,18),(.50,17),(.55,18),(.65,19)]:
                out=self.tick(d,t,g,speed=v);self.assertEqual(out[2:],(0,0));self.assertTrue(d.turb_block);self.assertIsNone(d.kick_at)
            self.tick(d,.70,g,rt=0,speed=19)
            self.assertTrue(d.turb_block)
            self.assertEqual(self.tick(d,.90,g,speed=20)[:2],(40,40));self.assertIsNone(d.turb_gear)
    def test_neutral_and_gap_do_not_erase_downshift(self):
        for gap in ('neutral','missing'):
            d=DriveTexture();self.tick(d,0,5)
            self.tick(d,.2,0 if gap=='neutral' else None,valid=gap=='neutral')
            out=self.tick(d,.4,4);self.assertEqual(out[2:],(0,0));self.assertTrue(d.turb_block)
            self.tick(d,.5,None,valid=False);self.assertEqual(self.tick(d,.7,4)[2:],(0,0));self.assertTrue(d.turb_block)
    def test_brake_does_not_unlock_held_throttle(self):
        d=DriveTexture();self.tick(d,0,3);self.tick(d,.2,2)
        self.tick(d,.3,2,lt=220);self.assertEqual(self.tick(d,.5,2)[2:],(0,0));self.assertTrue(d.turb_block)
    def test_turbulence_toggle_keeps_kicks_and_coast(self):
        d=DriveTexture();d.turbulence_enabled=False
        self.assertEqual(self.tick(d,0,1),(40,40,0,35));self.assertEqual(self.tick(d,.40,1)[2:],(0,0))
        self.tick(d,.41,1,rt=0);self.assertEqual(self.tick(d,4.41,1,rt=0)[2:],(2,0))
        e=Engine(lambda *a,**k:None);e.configure(read_profile(dict(BASE,drive_turbulence='off')))
        self.assertFalse(e.drive.drive_turbulence)
        e.drive.pulse('gear',GEAR,0,0);self.assertGreater(e.drive.pulses['gear'][1][0][3],0)
    def test_reverse_texture_and_stop_gate(self):
        d=DriveTexture();self.tick(d,0,3)
        self.tick(d,.1,-1,rt=0,lt=220,speed=15);self.assertFalse(d.reverse_confirmed)
        for t in (.2,.34):self.tick(d,t,-1,rt=0,lt=220,speed=0)
        vals=[self.tick(d,.35+i*.005,-1,rt=0,lt=220,speed=2)[1] for i in range(100)]
        self.assertTrue(d.reverse_confirmed);self.assertEqual(set(vals),{2,5})
    def test_weapon_immediate_mains_protection(self):
        for name in ('Harpoon fire','Audio retract · test','Vehicle shotgun test','Sniper test'):
            e=Engine(lambda *a,**k:None);e.configure(read_profile(BASE));e._position('driver',0,'telemetry')
            e.drive.motor=lambda t:(1,5,4,4)
            self.assertEqual(e.mix(.5,ZERO,False)[0][2:],(4,4))
            e.effect(.51,name,.5,lambda a:ZERO,90)
            self.assertEqual(e.mix(.51,ZERO,True)[0][2:],(0,0),name)
            self.assertEqual(e.mix(.52,(0,0,2,1),True)[0][2:],(2,1),name)
            self.assertEqual(e.mix(.55,ZERO,True)[0][2:],(0,0),name)
    def test_shift_priority_and_toggle_at_vehicle_output(self):
        for enabled in (True,False):
            v=Vehicle(speed_feedback=True);v.new_driving=True;v.drive_strength='high';v.drive_turbulence=enabled;v.update(dict(type='mode',driving=True,bootstrap=True),0)
            for i in range(100):
                t=i*.01;g=1 if i<40 else 2
                for n,x in [('gear',g),('rpm',.7),('contact_candidate',1)]:v.update(dict(type='state',name=n,value=x,context='car'),t)
                v.update(dict(type='motion_speed_candidate',context='car',value=15),t);v.update(dict(type='input',lt=0,rt=220),t)
                out=v.motor(t)
                if 'gear' in v.pulses:
                    self.assertEqual(out[:2],(0,0));self.assertIn(out[2:],((13,10),(8,4),(0,0)))
    def test_legacy_boost_unaffected(self):
        v=Vehicle();v.mode(True);v.pulse('boost',BOOST,0,0);self.assertEqual(v.pulses['boost'][1],BOOST)

if __name__=='__main__':unittest.main()
