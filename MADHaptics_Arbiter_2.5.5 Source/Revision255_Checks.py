"""Offline checks for player ownership, timing, motor selection and packet routing."""
import unittest
from unittest.mock import Mock,patch
from Integration_Checks import engine,play,frame,S
from Integration_253_Checks import anim,audio
from Traversal_Checks import L,T
from approved_actions import HybridEngine
from MaxObserver.audio_forward import forwardable_audio
from experimental_output import OFF, Sony, Pads, Driving, open_route
from settings_panel import BASE,public,read_profile

def actions():
    return HybridEngine(lambda *args,**kw:None)

class Ownership(unittest.TestCase):
    def test_ladder_filter(self):
        for name in ('plr_ladder_footsteps','plr_slide_down_ladder','physics_wood_crash'):
            self.assertTrue(forwardable_audio(audio(name,1),set()))
    def test_npc_ladder(self):
        e=engine()
        for name in ('npc_ladder_footsteps','npc_slide_down_ladder','plr_slide_ladder'):
            e.audio(audio(name,1),1)
        e.audio(audio('plr_slide_down_ladder',1,'sound_getName'),1)
        for i,name in enumerate(('enter_top_down_lf','start_slide_down_rf','slide_down','stop_slide_down_rf','exit_top_lf')):
            t=1.01+i*.08
            play(e,L+name+'_weapon.ban',t,.55,.6)
            self.assertFalse(any(frame(e,t)))
    def test_player_ladder_reordered(self):
        e=engine()
        play(e,L+'enter_bottom_lf.ban',1)
        self.assertFalse(any(frame(e,1)))
        e.audio(audio('plr_ladder_footsteps',1.25),1.25)
        self.assertEqual(frame(e,1.26),(0,0,12,9))
        play(e,L+'slide_down.ban',2)
        e.audio(audio('plr_slide_down_ladder',2.05),2.05)
        e.audio(audio('npc_slide_down_ladder',2.06),2.06)
        self.assertEqual(frame(e,2.07),(5,5,0,0))
    def sniper(self):
        e=engine()
        play(e,S+'aim_rotate_360.ban',1)
        self.assertEqual(e.position,'sniper')
        return e
    def test_enemy_shot_and_player_telemetry(self):
        e=self.sniper()
        e.audio(audio('sniper_fire_plr',1.1),1.1)
        self.assertFalse(any(frame(e,1.12)))
        e.event(dict(type='vehicle_telemetry',id=9),1.2)
        e.event(dict(type='game_event',name='sniper.fired'),1.21)
        self.assertEqual(frame(e,1.23),(100,)*4)
        self.assertEqual(sum(a[4].startswith('Sniper ') for a in e.effects),1)
    def test_own_sniper_fallback(self):
        e=self.sniper()
        e.pad_sample({'rt':200},1.1)
        e.audio(audio('sniper_fire_plr',1.2),1.2)
        self.assertEqual(frame(e,1.21),(100,)*4)
    def test_sniper_reject_unrelated_vehicle(self):
        e=self.sniper()
        e.event(dict(type='vehicle_telemetry',id=9,details={'vehicle_match':False}),1.1)
        self.assertFalse(any(frame(e,1.12)))

class Timing(unittest.TestCase):
    def test_shiv_survives_clip_handoff(self):
        e=engine()
        stem='combat/armed/sk012_mmax_fby_ca_shiv_attack_critical_floored_faceup_headside'
        e.anim(anim(stem+'_into.ban',1,.01,.3),1)
        e.audio(audio('knife_woosh_light',1.25),1.25)
        e.anim(anim(stem+'.ban',1.268,0,2,'next'),1.268)
        self.assertEqual(frame(e,1.30),(38,38,100,100))
        self.assertEqual(frame(e,1.37)[2:],(0,0))
    def test_master_preserves_distinction(self):
        e=engine();e.grand={'master':True}
        e._shiv_jolt(1)
        self.assertEqual(e.effects[-1][2](.01),(0,0,0,50))
        e._shiv_jolt(1.5,True)
        self.assertEqual(e.effects[-1][2](.01),(55,55,100,100))
    def test_crate_marker_and_audio(self):
        for marker in (True,False):
            h=actions()
            p='general/sk012_mmax_fby_gn_stomp_low_object_end.ban'
            h.process(anim(p,1,.01,3),1)
            self.assertFalse(any(h.tick(1)[0]))
            if marker:h.process(anim(p,1.5,.54,3),1.5)
            self.assertEqual(any(h.tick(1.5)[0]),marker)
            h.process(audio('physics_wood_crash',1.59),1.59)
            h.tick(1.59)
            self.assertEqual(len(h.effects),1)
            self.assertEqual(h.effects[0].start,1.5 if marker else 1.59)
    def test_wood_alone(self):
        h=actions();h.process(audio('physics_wood_crash',1),1)
        self.assertFalse(any(h.tick(1)[0]))
    def test_jimmy_pause_reverse_and_exit(self):
        h=actions()
        def pose(t,c):
            h.process(anim('general/sk012_mmax_fby_wi_loot_jimmy_door.ban',t,c,2),t)
        pose(1,.8)
        for i in range(10):
            t=1+i*.04;pose(t,.8+i*.01)
            h.process(dict(type='game_event',name='snd_mash_jimmybar_pressed'),t)
        self.assertEqual(h.tick(1.4)[0],(40,40,0,40))
        pose(1.45,.86)
        self.assertEqual(h.tick(1.45)[0],(39.4,39.4,0,39.4))
        pose(1.49,.91)
        self.assertEqual(h.tick(1.6)[0],(39.4,39.4,0,39.4))
        h.process(anim('general/sk012_mmax_fby_wi_loot_jimmy_door_exit.ban',1.62),1.62)
        self.assertFalse(any(h.tick(1.62)[0]))
    def test_evade_prediction(self):
        h=actions()
        p='general/sk012_mmax_fby_cu_evade_into_180r.ban'
        for t,c in [(1,.12),(1.04,.14)]:
            h.process(anim(p,t,c,.2),t)
        self.assertFalse(any(h.tick(1.11)[0]))
        self.assertEqual(h.tick(1.117)[0],(0,0,12,12))
        h.process(anim(p,1.12,.19,.2),1.12)
        self.assertEqual(len(h.evade.pending),1)
    def test_forward_requires_roll(self):
        h=actions()
        p='general/sk012_mmax_fby_cu_evade_to_idle.ban'
        h.process(anim(p,1,.31,1.63),1)
        self.assertFalse(any(h.tick(1)[0]))
        h.process(audio('plr_foley_evade',2),2)
        h.process(anim(p,2.2,.21,1.63),2.2)
        h.process(anim(p,2.25,.26,1.63),2.25)
        self.assertTrue(any(h.tick(2.295)[0]))
    def test_fuel(self):
        e=engine()
        for t in (0,.5,1.1,1.7,2.3):
            self.assertEqual(e.interaction_values('fuel',t+.14)[2:],(3,0))
            self.assertEqual(e.interaction_values('fuel',t+.15)[2:],(0,3))
            self.assertEqual(e.interaction_values('fuel',t+.42)[2:],(0,0))

class Routing(unittest.TestCase):
    def test_ram_tiers(self):
        e=engine(strong_ramming=False)
        for ratio,lt,main in ((.25,10,50),(.6,24,80),(1,40,100)):
            self.assertEqual(e.drive.ram_sequence(ratio)[0],(25,lt,lt,main,main))
    def test_adapted_actions(self):
        e=engine();e.hardware_channels=2
        for name,v,expected in [('Jimmy Bar mash pressure',(8,16,0,24),(24,16)),
                ('Stealth strangle tension',(5,5,0,0),(5,5)),('Shotgun shot',(100,)*4,(100,100)),
                ('Low-object crate stomp · end insertion',(70,)*4,(70,70)),
                ('Bailout body-roll',(0,0,26,12),(26,12)),('Evade movement',(0,0,12,12),(12,12))]:
            self.assertEqual(e._approved_candidate_levels(v,name),(0,0,*expected))
    def test_sony_packets(self):
        for name,channels in [('sense',4),('ds4',2)]:
            with patch('experimental_output.USB.__init__',lambda obj,kind:setattr(obj,'kind',kind)):
                s=Sony(dict(experimental=name,translate=True,adaptive=True,shifts=True))
            e=engine();e.hardware_channels=s.channels
            self.assertEqual(s.channels,channels)
            play(e,T+'start.ban')
            out=frame(e,1.01)
            s.send=Mock()
            if s.driving:s.live(e,1.01,out)
            else:s.write(out)
            data=s.send.call_args[0][0]
            if name=='sense':
                self.assertEqual(data[3:5],bytes([230,230]))
                for i in [11,22]:self.assertNotEqual(data[i:i+11],OFF)
            else:self.assertEqual(data[4:6],bytes([230,230]))
    def test_trackpads_and_grips(self):
        with patch('experimental_output.USB') as usb:
            usb.return_value.dev.send_feature_report.return_value=65
            xi=Mock();p=Pads(xi)
            with patch('experimental_output.time.monotonic',side_effect=[1,1.01,1.03]):
                for i in range(3):p.write((10,20,50,80))
            xi.write.assert_called_with((0,0,50,80))
            self.assertEqual(p.usb.dev.send_feature_report.call_count,4)
    def test_steam_two_motor(self):
        with patch('minput.XInputRoute') as xi:
            xi.return_value.channels=2
            for profile in ('steam_deck','steam_controller','virtual'):
                r=open_route(dict(experimental=profile,pads=False))
                e=engine();e.hardware_channels=r.channels
                play(e,T+'start.ban')
                self.assertEqual(frame(e,1.01),(0,0,90,90))
    def test_migration(self):
        old=public(dict(BASE,boost_haptics=False,strong_ramming=True))
        old['version']='2.5.4'
        migrated=read_profile(old)
        self.assertFalse(migrated['boost_haptics'])
        self.assertTrue(migrated['strong_ramming'])
        self.assertEqual(public(migrated)['version'],'2.5.5')
    def test_delayed_camera_and_long_climb(self):
        e=engine()
        play(e,L+'enter_bottom_still_lf.ban',1)
        e.event(dict(type='game_event',name='cam.activate.wasteland.exploration.narrow'),1.04)
        self.assertEqual(frame(e,1.05),(0,0,12,9))
        for t in [2,3,4,5]:play(e,L+'up_lf_to_rf.ban',t)
        e._position('foot',5.2,'on foot')
        e._position('unknown',5.5,'expired')
        play(e,L+'exit_top_lf.ban',6,.53)
        self.assertEqual(frame(e,6.01),(0,0,12,9))
    def test_trackpad_refresh_without_new_levels(self):
        from FinalTest import Runtime
        import queue
        r=Runtime(queue.Queue());r.guard=Mock();r.guard.write.side_effect=lambda v:v
        r.route=Mock(refresh_pads=True);r.engine=engine()
        r.engine.mix=Mock(return_value=((5,5,0,0),'movement'))
        last=r.write_frame(1,0)
        for t in [1.01,1.02,1.03]:last=r.write_frame(t,last)
        self.assertEqual(r.guard.write.call_count,2)
    def test_shiv_native_channels_after_animation_transition(self):
        for channels in (2,4):
            e=engine();e.hardware_channels=channels
            p='combat/armed/sk012_mmax_fby_ca_shiv_attack_critical_floored_faceup_headside'
            e.anim(anim(p+'_into.ban',1,.01,.3),1)
            e.audio(audio('knife_woosh_light',1.25),1.25)
            e.anim(anim(p+'.ban',1.268,0,2,'next'),1.268)
            self.assertGreaterEqual(max(frame(e,1.31)[2:]),95)
    def test_forward_previous_tail_cannot_advance_new_audio(self):
        h=actions()
        h.process(audio('plr_foley_evade',1),1)
        h.process(anim('general/sk012_mmax_fby_cu_evade_to_run.ban',1.04,.44,.7),1.04)
        self.assertFalse(any(h.tick(1.05)[0]))
        self.assertTrue(any(h.tick(1.31)[0]))
