import unittest,csv,queue
from pathlib import Path
from FinalTest import Runtime
from calculated import Lab
from calculated_drive import LiveRoad
from settings_panel import BASE,read_profile
from MadMax_HapticArbiter_Capture import BOOST
from stealth_trial import Stealth
Z=(0,)*4
class Successor(unittest.TestCase):
    def setUp(self):
        self.e=Runtime(queue.Queue()).engine
        self.e.configure(dict(BASE,drive_strength='calculated'))
        self.v=self.e.drive
        self.v.update(dict(type='mode',driving=True),0)
        self.lab=Lab()
    def state(self,t,n,v):
        return self.v.update(dict(type='state',context='A',name=n,value=v),t)
    def clip(self,n,t):
        self.lab.observe(dict(type='animation_playback',clip_paths=['animations/characters/mmax/'+n]),t,t)
    def sound(self,n,t):
        self.lab.observe(dict(type='field_audio',name=n,result=0),t,t)
    def test_all_assets(self):
        with Path('MaxObserver/clips.csv').open(encoding='utf-8-sig') as f:
            clips=[x[0].split('/')[-1] for x in csv.reader(f) if x and '/mmax/' in x[0]]
        smash=[p for p in clips if '_wi_weapon_smash_' in p or '_wi_shotgun_smash_' in p]
        self.assertEqual(len(smash),14)
        for i,n in enumerate(smash):
            t=i*.8
            self.clip(n,t)
            self.sound('winch_break',t)
            self.assertEqual(self.lab.effects(t),Z)
            self.sound('plr_shotgun_smash',t+.02)
            self.sound('snd_shotgun_smash_01',t+.04)
            self.assertEqual(self.lab.effects(t+.05),(min(100,70+15*i),)*4)
        self.assertEqual(self.lab.count['smash_hit'],14)
        self.clip(smash[0],30)
        self.sound('snd_shotgun_smash_02',30)
        self.assertEqual(self.lab.effects(30),(70,)*4)
        stealth=[p for p in clips if '_attack_stealth_' in p]
        self.assertEqual(len(stealth),9)
        for i,n in enumerate(stealth):
            self.clip(n,40+i)
            self.sound('snd_silent_kill_shiv_hit_01',40+i)
            self.assertEqual(self.lab.stealth.sample(40+i,self.e),(38,38,100,100))
    def test_snap(self):
        s=self.lab.stealth
        self.sound('snd_silent_kill_shiv_hit_01',0)
        self.assertEqual(s.sample(.01,self.e),Z)
        self.clip('sk012_mmax_fby_cu_attack_stealth_strangle_start.ban',1)
        self.sound('snd_spec_att_strangle_front_start_neckbreak_01',1)
        self.assertTrue(5<=s.sample(1.1,self.e)[0]<=10)
        self.assertEqual(s.sample(1.1,self.e)[2:],(0,0))
        self.sound('snd_foley_spec_att_strangle_back_end',1.12)
        self.assertFalse(s.closed)
        self.clip('sk012_mmax_fby_cu_attack_stealth_strangle_end.ban',1.15)
        self.sound('snd_foley_spec_att_strangle_back_end_neckbreak',1.2)
        for a,trig in [(.01,30),(.05,0),(.08,10)]:
            self.assertEqual(s.sample(1.2+a,self.e),(trig,trig,100,100))
        self.assertEqual(s.sample(2,self.e),Z)
        s.enabled=False
        self.clip('sk012_mmax_fby_cu_attack_stealth_strangle_end.ban',3)
        self.sound('npc_killmove_neckbreak',3)
        self.assertEqual(s.sample(3,self.e),Z)
        self.assertTrue(read_profile({**BASE})['strangle'])
    def test_boost(self):
        self.assertFalse(self.v.pulse('boost',BOOST,0))
        self.state(0,'boost',0);self.state(.2,'boost',1)
        self.assertIsNone(self.v.drive_texture.boost_at)
        self.e.position='driver';self.e.drive.driving=True;self.e.car_key='car-1'
        self.e.event({'type':'vehicle_telemetry','id':0,'eligible':True,'details':{'eligible':True,'vehicle_match':True,'vehicle':'car-1','caller_rva':'0x123','thread_id':1,'event_time_elapsed_ms':200}},.2)
        self.assertEqual(self.v.drive_texture.boost_at,.2)
        self.state(.5,'boost',1);self.state(.55,'boost',0)
        self.assertEqual(self.v.drive_texture.boost_at,.2)
        self.e.event({'type':'vehicle_telemetry','id':0,'eligible':True,'details':{'eligible':True,'vehicle_match':True,'vehicle':'car-1','caller_rva':'0x123','thread_id':1,'event_time_elapsed_ms':600}},.6)
        self.assertEqual(self.v.drive_texture.boost_at,.6)
    def test_band(self):
        road=LiveRoad()
        for i in range(130):road.wind_level(i*.05,.05,5,35,255,True,False,True)
        self.assertEqual(road.cap,35)
        self.assertTrue(road.wind_level(7,.05,5,30,100,True,False,True))
        for i in range(30):road.wind_level(8+i*.05,.05,5,25,255,True,False,True)
        self.assertEqual(road.wind,0)
        self.assertEqual(road.cap,35)
        for i in range(80):road.wind_level(10+i*.05,.05,5,45,255,True,True,True)
        self.assertEqual(road.cap,35)
    def test_entry(self):
        for i in range(90):
            t=i*.05
            self.v.update(dict(type='input',lt=0,rt=0,steer=0),t)
            for k,v in [('gear',1),('contact_candidate',1),('engine_running',int(i>=80))]:self.state(t,k,v)
            self.v.update(dict(type='motion_speed_candidate',value=0,context='A'),t)
            self.v.motor(t)
            self.assertEqual(self.v.entry_roar_started,i>=80)
        self.v.pulse('collision',[(100,0,0,100,100)],4.46)
        self.assertEqual(self.v.motor(4.47)[2:],(100,100))
        self.assertEqual(self.v.last_wake,4)
    def test_entry_already_running(self):
        for i in range(150):
            t=i*.05
            self.v.update(dict(type='input',lt=0,rt=0,steer=0),t)
            for k,v in [('gear',1),('contact_candidate',1),('engine_running',1)]:self.state(t,k,v)
            self.v.motor(t)
        self.assertFalse(self.v.entry_roar_started)
    def test_actual_pressure(self):
        def run(rpm,load):
            v=self.v
            v.update(dict(type='mode',driving=True,reset=True,bootstrap=True),0)
            for i in range(100):
                t=i*.02
                v.update(dict(type='input',lt=0,rt=255,steer=0),t)
                for k,value in [('gear',4),('contact_candidate',1),('load',load),('accelerator',1),('rpm',rpm)]:
                    if value is not None:self.state(t,k,value)
                v.update(dict(type='motion_speed_candidate',value=22,context='A'),t)
                out=v.motor(t)
            return out[1]
        self.assertGreater(run(.90,1),run(.35,1))
        self.assertGreater(run(.90,1),run(.90,.1))
        self.assertGreater(run(None,1),0)
        self.assertEqual(self.v.live.mode,'speed')
