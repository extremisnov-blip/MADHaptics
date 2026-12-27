import unittest
from integration import Engine, ZERO, CHOICES, INITIAL
from settings_panel import LABELS
from Combat_Checks import play, move, game, sound, pick, frame, gain
from MadMax_HapticArbiter_Capture import Vehicle, overlay

D='animations/characters/mmax/vehicle/driving/sk012_mmax_fby_vg_drive_idle_exist_add.ban'
F='animations/characters/mmax/general/sk012_mmax_fby_gn_idle_relax_add_breathe.ban'
S='animations/characters/mmax/vehicle/combat/sk012_mmax_fby_vc_sigv_sniper_'
def engine(**cfg):
    e=Engine(lambda *a,**kw:None)
    e.configure(cfg)
    e.native_enabled=True
    e.native(0,0,0)  # Observe neutral before admitting a new native origin.
    return e

class Integration(unittest.TestCase):
    def test_authority(self):
        e=engine()
        play(e,D)
        play(e,F.replace('fby_gn_idle_relax_add_breathe','prp_gn_run_relax_add_blank'),1.1)
        self.assertTrue(e.inside(1.1))
        play(e,F,1.2)
        e.event(dict(type='player_vehicle_candidate',details=dict(inside=True)),1.3)
        self.assertFalse(e.inside(1.3))
        self.assertFalse(e.drive.driving)
    def test_sniper(self):
        e=engine()
        play(e,D)
        play(e,S+'engage_driver_grab.ban',1.1)
        play(e,D,1.12)
        self.assertEqual(e.position,'sniper')
        self.assertFalse(e.drive.driving)
        play(e,S+'disengage_into_driver.ban',1.3)
        self.assertTrue(e.drive.driving)
        self.assertIsNone(e.drive.entry_at)
        play(e,S+'engage_from_trunk.ban',1.8)
        play(e,S+'disengage_into_rear.ban',2.2)
        self.assertFalse(e.inside(2.2))
    def test_origin(self):
        e=engine()
        e.native(65535,0,1)
        self.assertEqual(e.mix(1,ZERO,False)[0],(0,0,100,0))
        self.assertEqual(e.mix(1.01,ZERO,True)[0],ZERO)
        e.native(40000,0,1.02)
        self.assertEqual(e.mix(1.03,ZERO,False)[0],ZERO)
        e.native(0,0,1.04)
        e.mix(1.04,ZERO,False)
        e.native(65535,0,1.05)
        self.assertEqual(e.mix(1.05,ZERO,False)[0][2],100)
    def test_shot(self):
        e=engine(shotgun='50%')
        e.pulse(1,'Shotgun shot',(100,)*4,delay=.15)
        e.native(65535,65535,1.02)
        self.assertEqual(frame(e,1.03),(0,0,100,100))
        self.assertEqual(frame(e,1.16),(50,50,100,100))
    def test_drive(self):
        e=engine(road='classic')
        play(e,D)
        ref=Vehicle(speed_feedback=True)
        ref.update(dict(type='mode',driving=True),1)
        nonzero=0
        for i in range(500):
            t=1+i*.02
            for key,value in [('gear',min(5,1+i//90)),('rpm',.7),('contact_candidate',1),('engine_running',1),('accelerator',1)]:
                e.event(dict(type='weapon_signal_candidate',name='arbiter_vehicle_state',details=dict(state=key,value=value,vehicle='car')),t)
                ref.update(dict(type='state',name=key,value=value,context='car'),t)
            ref.update(dict(type='input',lt=0,rt=220,steer=0),t)
            e.pad_sample(dict(lt=0,rt=220),t)
            e.native(6553,13107,t)
            baseline=ref.motor(t)
            nonzero+=any(baseline)
            self.assertEqual(e.mix(t,ZERO,False)[0],tuple(map(max,baseline,(0,0,10,20))))
        self.assertGreater(nonzero,50)
        self.assertEqual(e.mix(t,(7,8,9,10),True)[0],(7,8,9,10))
    def test_blast(self):
        e=engine()
        play(e,D)
        e.effect(1,'Thunderstick · delayed trigger sweep',.2,lambda a:ZERO,80)
        e.native(65535,0,1.04)
        self.assertEqual(e.mix(1.04,ZERO,True)[0],ZERO)
        sound(e,'thunderstick_launcher_detonate',1.05)
        self.assertEqual(e.mix(1.06,ZERO,True)[0],(0,0,100,0))
        e.pulse(1.07,'Vehicle shotgun shot',(100,)*4)
        self.assertEqual(e.mix(1.08,ZERO,True)[0],(0,0,100,0))
    def test_legacy(self):
        e=engine(impulses='off',telegraph_intensity='high')
        e.event(dict(type='unblockable_icon'),1)
        self.assertEqual(e.mix(1.01,ZERO,False)[0][:2],(100,100))
        self.assertEqual(e.mix(1.02,(30,30,70,70),True)[0],(0,0,70,70))
    def test_options(self):
        for k,choices in CHOICES.items():
            self.assertEqual(len(LABELS.get(k,choices)),len(choices))
            self.assertIn(INITIAL[k],choices)
        for setting,foot,car in [('all',10,10),('foot',10,0),('vehicle',0,10),('off',0,0)]:
            e=engine(impulses=setting)
            self.assertEqual(e.mix(.5,(10,)*4,True)[0][0],foot)
            play(e,D)
            self.assertEqual(e.mix(1,(10,)*4,True)[0][0],car)
    def test_body_impact(self):
        e=engine()
        play(e,F)
        e.pulse(1,'Shotgun shot',(100,)*4,delay=.15)
        e.native(31000,16000,1.4)
        frame(e,1.5)
        frame(e,2.2)
        e.native(460,0,2.4)
        e.native(15824,5936,2.44)
        self.assertEqual(frame(e,2.45),(0,0,24,9))
        sound(e,'cha_hit_car_soft',2.5)
        self.assertEqual(frame(e,2.51),(0,0,24,9))
        cue=dict(name='max_hit_by_car_05',result=0,identity_route='sound_getName',paused=False)
        e.audio(cue,2.55)
        e.audio(cue,2.56)
        self.assertEqual(frame(e,2.58),(0,0,52,78))
        self.assertEqual(sum(x[4]=='Max struck by vehicle' for x in e.effects),1)
        self.assertEqual(frame(e,2.93),ZERO)
    def test_impact_protection(self):
        for driver in (True,False):
            e=engine()
            if driver:play(e,D)
            else:e.pulse(1,'Shotgun shot',(100,)*4,delay=.15)
            sound(e,'max_hit_by_car_05',1.06)
            self.assertEqual(any(x[4]=='Max struck by vehicle' for x in e.effects),not driver)
    def test_release_signals(self):
        e=engine()
        play(e,D)
        def signal(name,t,**kw):
            e.event(dict(type='weapon_signal_candidate',name=name,details=dict(vehicle='one',**kw)),t)
        signal('arbiter_vehicle_state',1.02,state='gear',value=1)
        signal('engine_start_candidate',1.03)
        self.assertEqual(e.drive.engine_start_at,1.03)
        for key,expect in [('other',False),('one',True)]:
            e.event(dict(type='graph_output',name='OnCollisionImpact',
                         details=dict(vehicle=key,vehicle_match=True)),1.04)
            self.assertEqual('body_contact' in e.drive.pulses,expect)
        e.event(dict(type='weapon_signal_candidate',name='arbiter_vehicle_state',
                    details=dict(vehicle='two',state='gear',value=2)),1.1)
        self.assertFalse(e.drive.pulses)
        self.assertEqual(e.car_key,'two')
    def test_forward_acceleration(self):
        e=engine()
        play(e,D)
        seen=False
        for i in range(400):
            t=1+i*.02
            for key,value in [('gear',4),('rpm',.8),('contact_candidate',1),('engine_running',1),('accelerator',1)]:
                e.event(dict(type='weapon_signal_candidate',name='arbiter_vehicle_state',details=dict(state=key,value=value,vehicle='car')),t)
            e.pad_sample(dict(lt=0,rt=220),t)
            out=e.mix(t,ZERO,False)[0]
            self.assertEqual(out[0],0)
            if i>120 and out[1]>0:
                seen=True
                self.assertEqual(out[2:],(0,0))
        self.assertTrue(seen)
