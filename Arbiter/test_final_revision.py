import unittest,random,tempfile,socket,json,time,threading
from pathlib import Path
from intensity_settings import *
from fifth_gear import FifthGearTexture
from MadMax_HapticArbiter_Capture import HapticArbiter, GameplayMixer, Vehicle, combat_origin_claim,custom_claim,combat_frame,PROFILES
from observation import snapshot,Publisher
from replay import recompute

class FinalRevision(unittest.TestCase):
    def test_native_curve(self):
        self.assertEqual(scale_native((0,25,40,100),'mad_max'),(0,50,100,100))
        self.assertEqual(scale_native((0,25,40,100),'very_high'),(0,50,80,100))
        self.assertEqual(scale_native((0,25,40,100),'mad_max_iv',False),(0,25,40,100))
        self.assertEqual(scale_native((0,25,40,100),'mad_max_of',True),(0,25,40,100))
        for setting in NATIVE_OPTIONS:
            vals=[scale_native((i,),setting)[0] for i in range(101)]
            self.assertEqual(vals,sorted(vals));self.assertEqual(vals[0],0);self.assertLessEqual(max(vals),100)
    def test_max_preserves_profile(self):
        for label,_,seq in PROFILES.values():
            peak=max(max(seg[1:]) for seg in seq)
            vals=[scale_combat(seg[1:],'max',label,peak) for seg in seq]
            if label in COMBAT_BOOST_LABELS:
                self.assertEqual(max(max(x) for x in vals),100)
                for seg,output in zip(seq,vals):
                    self.assertEqual(output,tuple(round(v*100/peak) for v in seg[1:]))
            else:self.assertEqual(vals,[seg[1:] for seg in seq])
    def test_telegraph_modes(self):
        for name,peak in zip(TELEGRAPH_OPTIONS,(0,10,40,80)):
            self.assertEqual(combat_frame((0,0,12,68),'light',68,80,False,'default',name),(peak,peak,12,68))
            self.assertEqual(combat_frame((0,0,12,68),'light',68,80,True,'default',name),(100,100,12,68))
            self.assertEqual(combat_frame((100,100,0,0),'counter_ready',100,80,False,'max',name),(100,100,0,0))
        g=GameplayMixer();g.telegraph_intensity='off';g.telegraph.update(1,1,1)
        self.assertFalse(g.normal_icon_overlay(1.06));self.assertEqual(g.motor(1.06,(0,0,0,0)),(0,0,0,0))
    def test_all_fifth_presets(self):
        f=FifthGearTexture();self.assertEqual(f.apply(0,.01,70,70,True),70)
        f.apply(5.2,.01,80,80,True);self.assertEqual(f.values,{'default':30,'intense':50,'conservative':20})
        f.apply(22,.01,80,80,True);self.assertEqual(f.values,{'default':10,'intense':20,'conservative':5})
        f.apply(23,.01,45,45,False,in_fifth=False);f.apply(24,.01,80,80,True)
        f.apply(24.6,.01,80,80,True);self.assertEqual(f.values,{'default':35,'intense':55,'conservative':20})
        f.apply(25,.01,80,80,True);self.assertEqual(f.values,{'default':20,'intense':35,'conservative':10})
        f.apply(45,.01,80,80,True);self.assertEqual(f.values,{'default':10,'intense':20,'conservative':5})
    def test_config_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'settings.json';s={**DEFAULTS,'native_intensity':'mad_max_iv','combat_intensity':'max','telegraph_intensity':'off','fifth_gear_intensity':'conservative'}
            save_settings(p,s);self.assertEqual(load_settings(p),s)
            self.assertEqual(validate({'native_intensity':'mad_max_iv'})['native_intensity'],'very_high_iv')
            self.assertEqual(validate({'native_intensity':'mad_max_iv','schema':1})['native_intensity'],'mad_max_iv')
    def test_replay_parity(self):
        rng=random.Random(1);count=0
        for driving in (False,True):
            for tele in TELEGRAPH_OPTIONS:
                for combat in COMBAT_OPTIONS:
                    for gear in FIFTH_OPTIONS:
                        g=GameplayMixer();g.telegraph_intensity=tele;g.mode(driving);v=Vehicle();v.fifth_gear_intensity=gear;v.mode(driving);v.wake_pending=False
                        a=HapticArbiter(origin_proxy=True,native_intensity='mad_max',combat_intensity=combat,telegraph_intensity=tele,fifth_gear_intensity=gear,custom_intensity='low');a.driving=driving
                        for i in range(260):
                            now=1+i*.02
                            if driving:
                                for name,val in [('rpm',1),('gear',5),('contact_candidate',1),('speed',42)]:v.update(dict(type='state',name=name,value=val,context='car'),now)
                                v.update(dict(type='input',lt=0,rt=180),now)
                            else:
                                if i%35==0:g.update(dict(type='combat_move',move_id=rng.choice([0,1,4,8,25,26])),now,now)
                                if i%35<15:g.update(dict(type='parry_progress',remaining=1-(i%35)/15),now,now)
                                if i%77==0:g.update(dict(type='combat_event',name='ply.counter.ready'),now,now)
                                if i%50 in (5,6,7):g.update(dict(type='unblockable_icon'),now,now)
                            if i%6==0:a.update(dict(type='native_request',left=rng.choice([0,29490,65535]),right=0,count=i+1,live=True,fault=None,age_ms=0),now,combat_origin_claim(now,g),g.driving)
                            g.telegraph.expire(now);custom=g.motor(now,v.motor(now),combat);claim=custom_claim(now,custom,g,v);a.ready_body_passthrough=g.ready_active(now);a.telegraph_reserved=bool(not g.driving and g.enabled and ((g.telegraph_intensity!='off' and g.telegraph.active(now)) or g.telegraph.red_active(now) or g.ready_active(now)));a.proxy_scope=not g.driving and g.enabled;a.icon_body_claim=combat_origin_claim(now,g) if g.normal_icon_overlay(now) else None
                            out=a.decide(now,custom,claim);f=snapshot(now,a,g,v,custom,claim,out,None);native,cu,hy=recompute(f,f['settings']);count+=1
                            self.assertEqual(tuple(hy),tuple(f['hybrid']));self.assertEqual(tuple(cu),tuple(f['custom']));self.assertEqual(tuple(native),tuple(f['native']))
        self.assertEqual(count,31200)
    def test_readonly_publisher(self):
        with socket.socket() as temp:
            temp.bind(('127.0.0.1',0));port=temp.getsockname()[1]
        with Publisher(port) as p:
            self.assertFalse(p.attached);p.publish({'t_us':1});self.assertEqual(p.seq,0)
            deadline=time.monotonic()+2
            while True:
                try:s=socket.create_connection(('127.0.0.1',port),timeout=.5);break
                except OSError:
                    if time.monotonic()>=deadline:raise
                    time.sleep(.02)
            with s, s.makefile('rb') as f:
                self.assertEqual(json.loads(f.readline())['schema'],3)
                for _ in range(100):
                    if p.attached:break
                    time.sleep(.005)
                self.assertTrue(p.attached);p.publish({'t_us':3});p.publish({'t_us':4})
                self.assertEqual(json.loads(f.readline())['seq'],1);self.assertEqual(json.loads(f.readline())['seq'],2)
