import unittest
from integration import Engine
from new_driving import DriveTexture,GEARS,COAST,REPEAT_HOLD,texture,ZERO
from MadMax_HapticArbiter_Capture import Vehicle, BOOST
from settings_panel import BASE,read_profile

class NewDrive(unittest.TestCase):
    def step(self,d,t,g,rt=220,speed=15,**kw):kw.setdefault("strength","very_high");return d.sample(t,g,(0,rt),speed,True,**kw)
    def run_for(self,d,start,duration,g,rt=220,speed=15,**kw):
        for i in range(round(duration*100)+1):
            t=start+i*.01;self.step(d,t,g,rt,speed,**kw)
        return d.stage
    def test_shapes(self):
        for g,(peak,side,rise,hold) in GEARS.items():
            d=DriveTexture();self.assertGreater(self.step(d,0,g)[1],0)
            self.assertEqual(self.run_for(d,.01,rise-.02,g),'climb')
            self.assertEqual(self.run_for(d,rise,.1,g),'baseline')
            vals=[self.step(d,rise+.11+i*.01,g)[:2] for i in range(10)]
            self.assertIn((side,peak),vals);self.assertTrue(all(min(v)>0 for v in vals))
            self.assertEqual(self.run_for(d,rise+.21,hold-.21,g),'calm')
            self.run_for(d,rise+hold+.01,.35,g)
            self.assertEqual(self.step(d,rise+hold+.37,g)[:2],(1,1 if g<=2 else 2))
    def test_texture(self):
        for i in range(200):self.assertEqual(texture(i*.025,3,10,(2,7)),(3,10) if i%2==0 else (2,7))
    def test_coast(self):
        d=DriveTexture();self.step(d,0,5)
        for g in (5,4,3,2,1):
            for i in range(50):
                out=self.step(d,(5-g)+.01*i,g,0,8)
                if (5-g)+.01*i<2:self.assertEqual(out[:2],COAST[g])
                else:self.assertLessEqual(out[1],COAST[g][1])
        self.assertEqual(self.step(d,6,1,0,0),ZERO)
        self.step(d,7,1,0,0);self.assertFalse(d.seen)
    def test_same_gear_speed_loss(self):
        d=DriveTexture();self.run_for(d,0,7,3,speed=20);self.assertEqual(d.stage,'calm')
        self.assertEqual(self.step(d,7.01,3,speed=18),(*COAST[3],0,0));self.assertEqual(d.stage,'coast')
        self.step(d,7.02,3,speed=17);self.step(d,7.03,3,speed=17.1);self.assertEqual(d.stage,'coast')
        self.assertGreater(self.step(d,7.04,3,speed=17.5)[1],0);self.assertEqual(d.stage,'climb');self.assertTrue(d.quiet)
        self.assertEqual(self.run_for(d,7.05,3+REPEAT_HOLD,3,speed=17.5),'calm')
    def test_repeat_reset(self):
        d=DriveTexture();self.run_for(d,0,5,5);self.step(d,5.01,5,0);self.step(d,5.02,5);self.assertTrue(d.quiet)
        self.assertEqual(self.run_for(d,5.03,5+REPEAT_HOLD,5),'calm')
        self.step(d,12,4,0);self.step(d,12.01,5);self.assertTrue(d.quiet)
        self.step(d,12.02,3,0);self.step(d,12.03,4,0);self.step(d,12.04,5);self.assertFalse(d.quiet)
    def test_reverse(self):
        d=DriveTexture()
        for i in range(21):self.assertEqual(d.sample(i*.01,-1,(220,0),0,True,strength="very_high"),ZERO)
        for i in range(301):v=d.sample(.21+i*.01,-1,(220,0),4,True,strength="very_high")
        self.assertEqual(v,(30,5,0,0));self.assertEqual(d.sample(3.22,-1,(0,0),4,True,strength="very_high"),(3,1,0,0))
    def test_optional_cruise(self):
        d=DriveTexture();self.run_for(d,0,3,2,cruise=True);self.step(d,3.01,2,0,cruise=True);self.step(d,3.02,2,cruise=True)
        self.run_for(d,3.03,2.6,2,cruise=True);self.assertEqual(self.step(d,5.64,2,cruise=True)[:2],(1,2))
    def test_strength_shift_stale(self):
        for strength,val in [('lowest',1),('low',2),('default',2),('high',3),('very_high',4)]:
            d=DriveTexture();self.assertEqual(self.step(d,0,1,shift=True,strength=strength),ZERO);self.assertEqual(d.instances,0)
            self.run_for(d,.22,2.1,1,strength=strength);self.assertEqual(self.step(d,2.33,1,strength=strength)[1],val)
            self.assertEqual(d.sample(2.35,1,(0,220),10,False),ZERO)
    def test_settings(self):
        self.assertEqual(BASE['driving_design'],'texture');self.assertEqual(BASE['drive_cruise'],'off')
        e=Engine(lambda *a,**k:None);e.configure(read_profile(dict(BASE,drive_strength="default",drive_strong_climb="off")));self.assertTrue(e.drive.new_driving);self.assertFalse(e.drive.drive_cruise)
    def vehicle(self):
        v=Vehicle(speed_feedback=True);v.new_driving=True;v.update(dict(type='mode',driving=True,bootstrap=True),0);return v
    def feed(self,v,t,g=3,rt=220,speed=15,contact=1):
        for name,x in [('gear',g),('rpm',.7),('contact_candidate',contact)]:v.update(dict(type='state',name=name,value=x,context='car'),t)
        v.update(dict(type='motion_speed_candidate',context='car',value=speed),t);v.update(dict(type='input',lt=0,rt=rt),t)
    def test_integrated_frames(self):
        v=self.vehicle();stages=set()
        for i in range(3100):
            t=i*.01;g=min(5,1+i//500) if i<2500 else 5 if i<2700 else 3 if i<2900 else 1
            self.feed(v,t,g,220 if i<2500 else 0);out=v.motor(t);stages.add(v.drive_texture.stage)
            self.assertTrue(all(type(x)==int and 0<=x<=100 for x in out))
            if v.drive_texture.stage=='shift':self.assertEqual(out[:2],(0,0))
            elif v.drive_texture.stage=='coast':self.assertLessEqual(out[1],COAST[v.drive_texture.gear][1])
        self.assertTrue({'shift','climb','baseline','calm','coast'}<=stages)
        self.assertEqual(v.motor(40),ZERO);v.mode(False);self.assertEqual(v.motor(41),ZERO)
    def test_boost_main_and_sparse_gear(self):
        v=self.vehicle();seen=[]
        for i in range(400):
            t=i*.01
            if i<100 or i>=200:self.feed(v,t)
            else:v.update(dict(type='input',lt=0,rt=220),t)
            if i==100:v.pulse('boost',BOOST,t,0)
            out=v.motor(t)
            if 100<=i<142:self.assertEqual(out[2:],(90,90))
            if 100<=i<180:seen.append(out[:2])
        self.assertEqual(set(seen),{(18,18)})
        self.assertIsNone(v.drive_texture.boost_at)
    def test_boost_first_high_and_shift_air(self):
        v=self.vehicle();self.feed(v,0);v.motor(0)
        self.assertEqual(v.update(dict(type='state',name='boost',value=1,context='car'),.01),'baseline')
        self.assertIsNone(v.drive_texture.boost_at)
        self.assertTrue(v.pulse('boost',BOOST,.01,0,confirmed=True))
        self.feed(v,.01);self.assertEqual(v.motor(.01)[:2],(18,18))
        v.pulse('gear',[(220,0,0,48,36)],.02,0);self.feed(v,.02);self.assertEqual(v.motor(.02)[:2],(18,18))
        self.feed(v,.36);self.assertEqual(v.motor(.36)[:2],(18,18))
        self.feed(v,.37,contact=0);self.assertEqual(v.motor(.37),ZERO);self.assertEqual(v.drive_texture.boost_at,.01);self.assertEqual(v.drive_texture.boost_status,'airborne_main_only')
    def test_boost_audio_to_mixer_without_gear(self):
        e=Engine(lambda *a,**k:None);e.configure(read_profile(dict(BASE,drive_strength='default',drive_strong_climb='off')));e._position('driver',0,'telemetry')
        for i in range(50):
            t=i*.01;e.pad_sample(dict(lt=0,rt=220),t);e.mix(t,ZERO,False)
        e.event({'type':'vehicle_telemetry','id':0,'eligible':True,'details':{'eligible':True,'vehicle_match':True,'vehicle':'car','caller_rva':'0x100','thread_id':1,'event_time_elapsed_ms':1000}},.51)
        self.assertIsNotNone(e.drive.drive_texture.boost_at)
        seen=set()
        for i in range(80):
            t=.55+i*.01;e.pad_sample(dict(lt=0,rt=220),t);out,_=e.mix(t,ZERO,False);seen.add(out[:2])
            if i<42:self.assertEqual(out[2:],(90,90))
        self.assertIn((18,18),seen)

    def test_mixer_and_native(self):
        e=Engine(lambda *a,**k:None);e.configure(read_profile(dict(BASE,drive_strength="default",drive_strong_climb="off")));e.native_enabled=True;e.native(0,0,0);e._position('driver',0,'telemetry')
        seen=set()
        for i in range(700):
            t=i*.01
            for name,x in [('gear',2),('rpm',.6),('contact_candidate',1)]:e.event(dict(type='weapon_signal_candidate',name='arbiter_vehicle_state',details=dict(state=name,value=x,vehicle='car')),t)
            e.event(dict(type='weapon_signal_candidate',name='player_vehicle_speed',details=dict(value=15,vehicle='car')),t)
            e.pad_sample(dict(lt=0,rt=220),t);e.native(6553,13107,t)
            if i==500:e.drive.pulse('boost',BOOST,t,0)
            out,_=e.mix(t,ZERO,False)
            if i<500:
                self.assertEqual(out[2],10);self.assertGreaterEqual(out[3],20);self.assertLessEqual(out[3],23)
                if i>100:self.assertEqual(out[2:],(10,20))
            elif i<580:seen.add(out[:2])
        self.assertEqual(seen,{(18,18)})

if __name__=='__main__':unittest.main()
