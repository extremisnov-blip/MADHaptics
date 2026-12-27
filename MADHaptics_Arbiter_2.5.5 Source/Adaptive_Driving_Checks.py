"""Adaptive driving: deterministic tests of the new state transitions and actual mixer."""
import unittest
from integration import Engine
from new_driving import DriveTexture,GEARS,MIN_RISE,COAST,ZERO,BRAKE_GAIN
from MadMax_HapticArbiter_Capture import Vehicle,GEAR,BOOST,BRAKE
from settings_panel import BASE,read_profile

class AdaptiveChecks(unittest.TestCase):
    def tick(self,d,t,g,rt=220,lt=0,speed=12,shift=False,valid=True):
        return d.sample(t,g,(lt,rt),speed,valid,shift,strength="very_high")
    def span(self,d,t,g,length,rt=220,lt=0,speed=12,shift=False):
        for i in range(round(length*100)):
            self.tick(d,t+i*.01,g,rt,lt,speed,shift)
        return t+length
    def test_fast_chain(self):
        d=DriveTexture();t=self.span(d,0,1,1.2)
        t=self.span(d,t,2,.22,shift=True)
        self.assertAlmostEqual(d.rise_seconds,1.5,places=2)
        t=self.span(d,t,2,1.25)
        t=self.span(d,t,3,.22,shift=True)
        self.assertGreaterEqual(d.rise_seconds,1.5);self.assertLess(d.rise_seconds,2.0)
        t=self.span(d,t,3,1.0)
        t=self.span(d,t,4,.22,shift=True)
        self.assertGreaterEqual(d.rise_seconds,1.5);self.assertLess(d.rise_seconds,2.0)
        t=self.span(d,t,4,1.1)
        t=self.span(d,t,5,.22,shift=True)
        self.assertGreaterEqual(d.rise_seconds,2.5);self.assertLess(d.rise_seconds,3.0)
        t=self.span(d,t,5,2.8);self.assertEqual(d.stage,'baseline')
    def test_slow_chain_not_stretched(self):
        d=DriveTexture();t=self.span(d,0,1,3.0);t=self.span(d,t,2,.22,shift=True)
        self.assertEqual(d.rise_seconds,2.5)
        t=self.span(d,t,2,4);self.tick(d,t,3,shift=True);self.assertEqual(d.rise_seconds,3)
    def test_release_during_pause(self):
        d=DriveTexture();t=self.span(d,0,1,1.2);self.tick(d,t,2,shift=True);self.assertEqual(d.rise_seconds,1.5)
        self.tick(d,t+.05,2,rt=0,shift=True);self.tick(d,t+.23,2)
        self.assertEqual(d.rise_seconds,2.5);self.assertEqual(d.factor,1)
    def test_release_before_shift(self):
        d=DriveTexture();t=self.span(d,0,1,1.0);self.tick(d,t,1,rt=0);self.tick(d,t+.02,2,shift=True)
        self.assertEqual(d.rise_seconds,2.5)
    def test_brake_downshift_and_loss_break_chain(self):
        for condition in ('brake','downshift','loss','boost','invalid'):
            d=DriveTexture();t=self.span(d,0,1,1.2);t=self.span(d,t,2,.22,shift=True);t=self.span(d,t,2,.8)
            if condition=='brake':self.tick(d,t,2,lt=90)
            if condition=='downshift':self.tick(d,t,1,shift=True)
            if condition=='loss':self.tick(d,t,2,speed=9)
            if condition=='boost':d.boost(t)
            if condition=='invalid':self.tick(d,t,2,valid=False)
            self.assertFalse(d.chain_eligible,condition)
            self.tick(d,t+.02,3,shift=True)
            if condition=='boost':
                self.assertIsNone(d.rise_seconds);self.tick(d,t+.24,3)
            self.assertEqual(d.rise_seconds,3,condition)
    def test_motor_scope_and_calm_fade(self):
        for g,(peak,side,rise,hold) in GEARS.items():
            d=DriveTexture()
            if g>1:self.tick(d,-.33,g-1);self.tick(d,-.32,g,shift=True)
            self.span(d,0,g,rise/2)
            v=[self.tick(d,rise/2+i*.01,g)[2:] for i in range(40)]
            expected={1:0,2:0,3:0,4:1,5:5}[g]
            self.assertEqual(max(x[0] for x in v),expected)
            self.assertEqual(max(x[1] for x in v),expected)
            self.span(d,rise/2+.40,g,rise/2+4.1-.40)
            self.assertEqual(self.tick(d,rise+4.2,g)[2:],(0,0))
    def test_reverse_needs_stop(self):
        d=DriveTexture();self.tick(d,0,3,speed=15)
        for i in range(30):
            out=self.tick(d,.01+i*.01,-1,rt=0,lt=220,speed=10)
            self.assertFalse(d.reverse_confirmed);self.assertEqual(out,(*COAST[3],0,0))
        self.span(d,.31,-1,.15,rt=0,lt=220,speed=0)
        self.assertTrue(d.reverse_ready);self.assertFalse(d.reverse_confirmed)
        self.assertEqual(self.tick(d,.46,-1,rt=0,lt=220,speed=.5),ZERO)
        self.assertEqual(self.tick(d,.47,-1,rt=0,lt=220,speed=1.0),(10,5,0,0))
        self.assertTrue(d.reverse_confirmed)
        self.assertEqual(self.tick(d,.48,-1,rt=0,lt=0,speed=1.1),(3,1,0,0))
        self.assertEqual(self.tick(d,.49,-1,rt=0,lt=0,speed=0),ZERO)
    def test_reverse_missing_speed_and_expired_permission(self):
        for stale in (True,False):
            d=DriveTexture();self.span(d,0,1,.2,rt=0,lt=220,speed=0)
            if stale:self.tick(d,.20,-1,rt=0,lt=220,speed=None)
            self.tick(d,1,-1,rt=0,lt=220,speed=3)
            self.assertFalse(d.reverse_confirmed)
    def test_forward_stop_then_reverse_gear_debounce(self):
        d=DriveTexture();self.span(d,0,1,.2,rt=0,lt=220,speed=0)
        self.tick(d,.2,1,rt=0,lt=220,speed=1.1)
        self.tick(d,.3,-1,rt=0,lt=220,speed=1.4)
        self.assertTrue(d.reverse_confirmed)
    def feed(self,v,t,g,rt=220,lt=0,speed=12,contact=1):
        for name,x in [('gear',g),('rpm',.7),('contact_candidate',contact)]:v.update(dict(type='state',name=name,value=x,context='car'),t)
        v.update(dict(type='motion_speed_candidate',context='car',value=speed),t);v.update(dict(type='input',lt=lt,rt=rt),t)
        return v.motor(t)
    def vehicle(self,new=True):
        v=Vehicle(speed_feedback=True);v.new_driving=new;v.update(dict(type='mode',driving=True,bootstrap=True),0);return v
    def test_soft_gear_kick_in_new_design(self):
        v=self.vehicle()
        for i in range(90):self.feed(v,i*.01,1 if i<30 else 2)
        self.assertEqual(v.last['gear'],.42)
        v=self.vehicle()
        for i in range(50):
            out=self.feed(v,i*.01,1 if i<30 else 2)
            if 'gear' in v.pulses:
                self.assertEqual(v.pulses['gear'][1],[(85,0,0,9,6),(135,0,0,5,3),(100,0,0,0,0)])
                self.assertEqual(out,(0,0,9,6))
    def test_braking_and_early_reverse_indication(self):
        v=self.vehicle()
        for i in range(50):self.feed(v,i*.01,3,speed=30)
        for i in range(50,100):out=self.feed(v,i*.01,-1,rt=0,lt=220,speed=30-(i-50)*.25)
        self.assertFalse(v.drive_texture.reverse_confirmed);self.assertTrue(v.braking)
        self.assertNotEqual(v.drive_texture.stage,'reverse');self.assertLess(out[0],30)
        for i in range(100,125):out=self.feed(v,i*.01,-1,rt=0,lt=220,speed=0)
        self.assertFalse(v.drive_texture.reverse_confirmed)
        for i in range(125,150):out=self.feed(v,i*.01,-1,rt=0,lt=220,speed=2)
        self.assertTrue(v.drive_texture.reverse_confirmed);self.assertFalse(v.braking);self.assertEqual(v.brake_strength,0)
        self.assertEqual(v.drive_texture.stage,'reverse')
    def test_integrated_fast_shift(self):
        v=self.vehicle()
        for i in range(280):
            g=1 if i<120 else 2 if i<250 else 3
            out=self.feed(v,i*.01,g,speed=8+i*.05)
            if v.drive_texture.stage=='shift':self.assertEqual(out[:2],(0,0))
        self.assertEqual(v.gear,3)
        self.assertGreaterEqual(v.drive_texture.rise_seconds,1.5)
        self.assertLess(v.drive_texture.rise_seconds,2.0)
    def test_boost_survives_nonprotective_claim(self):
        e=Engine(lambda *a,**kw:None);e.configure(read_profile(dict(BASE,drive_strength="default",drive_strong_climb="off")));e._position('driver',0,'telemetry')
        for i in range(30):
            t=i*.01;e.pad_sample(dict(lt=0,rt=220),t);e.mix(t,ZERO,False)
        e.drive.pulse('boost',BOOST,.30,0)
        e.effect(.30,'08 basic light',.2,lambda a:(0,0,10,10),20)
        e.pad_sample(dict(lt=0,rt=220),.31)
        self.assertEqual(e.mix(.31,(0,0,10,10),True)[0][:2],(18,18))
        e.cfg['vehicle_triggers']='off'
        self.assertEqual(e.mix(.32,(0,0,10,10),True)[0][:2],(0,0))
    def test_brake_gain(self):
        peaks=[]
        for new in (False,True):
            v=self.vehicle(new)
            for i in range(50):self.feed(v,i*.01,3,speed=40)
            out=[]
            for i in range(50,100):out.append(self.feed(v,i*.01,3,rt=0,lt=255,speed=40-(i-50)*.1))
            peaks.append(max(x[2] for x in out))
        self.assertLessEqual(peaks[1],round(peaks[0]*BRAKE_GAIN)+1)
    def test_boost_steady_recovery_and_expiry_when_blocked(self):
        v=self.vehicle()
        for i in range(40):self.feed(v,i*.01,3)
        v.pulse('boost',BOOST,.4,0)
        for i in range(40,120):self.assertEqual(self.feed(v,i*.01,3)[:2],(18,18))
        r=self.feed(v,1.35,3)[1];self.assertGreater(r,5);self.assertLess(r,18)
        self.feed(v,3.06,3);self.assertIsNone(v.drive_texture.boost_at)
        v.pulse('boost',BOOST,3.5,0)
        for i in range(350,590):self.feed(v,i*.01,3,rt=0,lt=220)
        self.assertIsNone(v.drive_texture.boost_at)
    def test_final_mixer_and_diagnostics(self):
        log=[];e=Engine(lambda *a,**kw:log.append((a,kw)));e.configure(read_profile(dict(BASE,drive_strength="default",drive_strong_climb="off")));e._position('driver',0,'telemetry')
        for i in range(50):
            t=i*.01;e.pad_sample(dict(lt=0,rt=220),t);e.mix(t,ZERO,False)
        e.event(dict(type='vehicle_telemetry',id=0,eligible=True,details={'eligible':True,'vehicle_match':True,'vehicle':'car','caller_rva':'0x100','thread_id':1,'event_time_elapsed_ms':1000}),.51)
        for i in range(80):
            t=.55+i*.01;e.pad_sample(dict(lt=0,rt=220),t);out,_=e.mix(t,ZERO,False);self.assertEqual(out[:2],(18,18))
        self.assertTrue(any('Boost trigger output' in str(a) and kw.get('levels')==(18,18) for a,kw in log))

if __name__=='__main__':unittest.main()
