import unittest
from new_driving import DriveTexture, GEARS, ZERO, density_gate
from MadMax_HapticArbiter_Capture import Vehicle, GEAR, BOOST

class TurbulenceChecks(unittest.TestCase):
    def tick(self,d,t,g,rt=255,lt=0,speed=15,shift=False,valid=True,strength='high'):
        return d.sample(t,g,(lt,rt),speed,valid,shift,strength=strength)
    def span(self,d,start,duration,g,**kw):
        return [self.tick(d,start+i*.01,g,**kw) for i in range(round(duration*100))]
    def qualify(self,d,g):
        self.tick(d,-.33,g-1);self.tick(d,-.32,g,shift=True)
    def test_kick_high_flat_95ms_every_gear(self):
        for g in GEARS:
            for throttle in (100,255):
                d=DriveTexture()
                for t in (0,.018,.05,.08,.094):self.assertEqual(self.tick(d,t,g,rt=throttle)[:2],(40,40))
                self.assertEqual(self.tick(d,.095,g,rt=throttle)[1],40);self.assertLess(self.tick(d,.245,g,rt=throttle)[1],40);self.assertLess(self.tick(d,.395,g,rt=throttle)[1],5)
    def test_kick_preset_scaling(self):
        for strength,peak in [('lowest',13),('low',20),('default',27),('high',40),('very_high',53)]:
            self.assertEqual(self.tick(DriveTexture(),0,3,strength=strength)[:2],(peak,peak))
    def test_main_levels_and_slow_texture(self):
        for g,expected in [(1,{(0,0)}),(2,{(0,0)}),(3,{(0,0)}),(4,{(0,0),(1,1)}),(5,{(3,3),(4,4)})]:
            d=DriveTexture()
            if g>1:self.qualify(d,g)
            self.span(d,0,.4,g)
            self.assertEqual({x[2:] for x in self.span(d,.4,.8,g)},expected)
    def test_baseline_decay_first_gear(self):
        for g in (1,2,3):
            d=DriveTexture();self.qualify(d,g) if g>1 else None
            self.span(d,0,.4,g)
            self.assertTrue(all(x[2:]==(0,0) for x in self.span(d,.4,4,g)))
    def test_density_declines(self):
        values=[density_gate(i/100,1) for i in range(100)]
        self.assertGreater(sum(values[:50]),sum(values[50:]))
        self.assertFalse(density_gate(1,1))
    def test_second_fourth_density_decay(self):
        for g in (4,):
            d=DriveTexture();self.qualify(d,g);rise=GEARS[g][2];self.span(d,0,rise,g)
            out=self.span(d,rise,2.01,g);self.assertEqual(out[0][2:],(1,1));self.assertEqual(out[-1][2:],(0,0));self.assertTrue(all(x[2]==x[3] for x in out));self.assertIn((0,0),[x[2:] for x in out[:-1]])
    def test_upshift_cuts_and_downshift_blocks_turbulence(self):
        d=DriveTexture();self.qualify(d,4);self.span(d,0,.6,4)
        self.assertEqual(self.tick(d,.6,5,shift=True),ZERO);self.assertIsNone(d.turb_gear)
        self.span(d,.61,.31,5,shift=True);self.tick(d,.93,5);self.assertEqual(d.turb_gear,5)
        self.assertEqual(self.tick(d,.94,4,shift=True),ZERO)
        self.span(d,.95,.31,4,shift=True)
        self.assertTrue(all(x[2:]==(0,0) for x in self.span(d,1.27,3,4)))
        self.tick(d,4.27,4,rt=0);self.tick(d,4.28,4);self.assertIsNone(d.turb_gear)
        self.tick(d,4.7,5,shift=True);self.tick(d,5.03,5);self.assertEqual(d.turb_gear,5)
    def test_release_and_cancel(self):
        for g in (4,5):
            d=DriveTexture();self.qualify(d,g);self.span(d,0,.6,g)
            out=self.span(d,.6,1.01,g,rt=0);self.assertGreater(max(x[2] for x in out),0);self.assertEqual(out[-1][2:],(0,0))
            d=DriveTexture();self.qualify(d,g);self.span(d,0,.6,g);self.tick(d,.6,g,rt=0);self.assertGreater(self.tick(d,.75,g)[2],0);self.assertIsNone(d.turb_release_at)
            self.assertEqual(self.tick(d,.8,g,rt=0,lt=255)[2:],(0,0));self.assertIsNone(d.turb_gear)
    def test_fifth_memory_independent_of_trigger_memory(self):
        d=DriveTexture();self.qualify(d,5);self.span(d,0,5,5);self.tick(d,5,5)
        self.assertEqual(d.turb_decay_duration,4);self.assertTrue(d.fifth_turb_seen)
        self.tick(d,5.1,5,rt=0);self.tick(d,5.3,5);self.assertEqual(d.turb_decay_duration,2)
        self.tick(d,5.4,3,rt=0);self.assertTrue(d.fifth_turb_seen)
        self.tick(d,5.5,5,shift=True);self.tick(d,5.83,5);self.assertEqual(d.turb_decay_duration,2)
        self.tick(d,5.9,1,rt=0);self.assertFalse(d.fifth_turb_seen)
        self.tick(d,6,5,shift=True);self.tick(d,6.33,5);self.assertEqual(d.turb_decay_duration,4)
    def test_fifth_decay_survives_trigger_calm(self):
        d=DriveTexture();self.qualify(d,5);self.span(d,0,5,5);self.tick(d,5,5)
        self.tick(d,5.01,5,rt=0);self.span(d,5.02,5,5)
        self.tick(d,10.02,5);self.assertEqual(d.turb_decay_duration,2)
        self.span(d,10.03,1.75,5);self.assertEqual(d.stage,'calm');self.assertIsNotNone(d.turb_gear)
        self.tick(d,12.03,5);self.assertIsNone(d.turb_gear)
    def test_stale_stop_air_cancel(self):
        for kwargs in ({'valid':False},{'rt':0,'speed':0},{'rt':0,'lt':255}):
            d=DriveTexture();self.tick(d,0,5);self.assertEqual(self.tick(d,.1,5,**kwargs)[2:],(0,0));self.assertIsNone(d.turb_gear)
    def feed(self,v,t,g=1,lt=255,rt=255):
        for n,x in [('gear',g),('rpm',.7),('contact_candidate',1)]:v.update(dict(type='state',name=n,value=x,context='car'),t)
        v.update(dict(type='motion_speed_candidate',context='car',value=3),t);v.update(dict(type='input',lt=lt,rt=rt),t)
        return v.motor(t)
    def test_burnout_main_caps_and_legacy(self):
        for new,expected in ((True,20),(False,100)):
            v=Vehicle(speed_feedback=True);v.new_driving=new;v.drive_strength='high';v.update(dict(type='mode',driving=True,bootstrap=True),0)
            out=[]
            for i in range(300):
                o=self.feed(v,i*.01)
                if v.rev_active is not None:out.append(o)
            self.assertTrue(out);self.assertEqual(max(x[2] for x in out),expected);self.assertEqual(max(x[3] for x in out),expected)
    def test_gear_kicks_scaled_only_new(self):
        for new,expected in ((True,[(85,0,0,13,10),(135,0,0,8,4),(100,0,0,0,0)]),(False,GEAR)):
            v=Vehicle();v.new_driving=new;v.drive_strength='high';v.mode(True);v.pulse('gear',GEAR,0,0)
            self.assertEqual(v.pulses['gear'][1],expected)
    def test_boost_slightly_reduced(self):
        v=Vehicle();v.new_driving=True;v.drive_strength='high';v.mode(True);v.pulse('boost',BOOST,0,0)
        self.assertEqual(v.pulses['boost'][1],[(425,0,0,90,90),(120,0,0,68,68),(95,0,0,32,32)]);self.assertEqual(v.drive_texture.boost_levels(.7,ZERO,'high')[:2],(27,27))

if __name__=='__main__':unittest.main()
