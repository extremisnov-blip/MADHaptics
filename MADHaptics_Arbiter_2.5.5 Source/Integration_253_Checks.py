import unittest
from approved_actions import HybridEngine
from integration import Engine
from MaxObserver.audio_forward import forwardable_audio
from settings_panel import BASE,select

MAX='animations/characters/mmax/'
def anim(path,t,clock=0.1,duration=1.0,control='c1'):
    return {'type':'animation_playback','owner':'Max','asset_actor_hint':'Max asset candidate','control':control,'clip_paths':[MAX+path],'clock_s':clock,'duration_s':duration,'weight':1.0}
def audio(name,t,route='event_getInfo',**kw):
    return {'type':'audio_playback','name':name,'identity_route':route,'result':0,'paused':False,**kw}

class ApprovedActions(unittest.TestCase):
    def setUp(self):self.h=HybridEngine(lambda *a,**k:None)
    def test_shotgun_event_family_and_draw_arm(self):
        self.h.process(anim('combat/armed/sk012_mmax_fby_cu_attack_shotgun_drawn_shoot_fwd_draw.ban',1),1.0)
        self.h.process(audio('plr_shotgun_draw',1.01),1.01)
        self.h.process(audio('shotgun_fire_default',1.20,call=1,handle=2,call_utc_ms=1200),1.20)
        levels,owner,names=self.h.tick(1.20)
        self.assertIn('Shotgun shot',names);self.assertEqual(levels,(100,100,100,100))
    def test_shotgun_execution_uses_actual_fire_event(self):
        self.h.process(anim('combat/armed/sk012_mmax_fby_cu_attack_shotgun_execute_grab_start.ban',1),1.0)
        self.h.process(audio('shotgun_fire_default',1.15,call=3,handle=4,call_utc_ms=1150),1.15)
        self.assertIn('Shotgun execution',self.h.tick(1.15)[2])
    def test_shotgun_rejects_non_fmod_and_vehicle(self):
        self.h.process(anim('combat/armed/sk012_mmax_fby_cu_attack_shotgun_drawn_shoot_fwd_draw.ban',1),1.0)
        self.h.process(audio('plr_shotgun_draw',1.01),1.01)
        self.h.bailout.position='driver'
        self.h.process(audio('shotgun_fire_default',1.1),1.1)
        self.assertNotIn('Shotgun shot',self.h.tick(1.1)[2])
    def test_evade_progress_and_mirrored_identities(self):
        for candidate in ('120l','180l','120r','180r'):
            h=HybridEngine(lambda *a,**k:None)
            h.process(anim(f'general/sk012_mmax_fby_cu_evade_into_{candidate}.ban',1,.1,1.0),1.0)
            self.assertNotIn('Evade movement',h.tick(1.0)[2])
            self.assertNotIn('Evade movement',h.tick(1.39)[2])
            h.process(anim(f'general/sk012_mmax_fby_cu_evade_into_{candidate}.ban',1.4,.89,1.0),1.4)
            self.assertIn('Evade movement',h.tick(1.4)[2])
        h=HybridEngine(lambda *a,**k:None)
        h.process(anim('general/sk012_mmax_fby_cu_evade_into_120r.ban',1,.1,1.0),1.0)
        self.assertNotIn('Evade movement',h.tick(1.5)[2])
    def test_jimmybar_insert_mash_and_break_completion(self):
        self.h.process(anim('general/sk012_mmax_fby_wi_loot_jimmy_door_rf.ban',2,.1,1.0,'j'),2.0)
        self.h.process(audio('01.jimmybar_into',2.05),2.05)
        self.h.process(anim('general/sk012_mmax_fby_wi_loot_jimmy_door.ban',2.2,.9,2.0,'j'),2.2)
        self.assertIn('Jimmy Bar RF insertion',self.h.tick(2.2)[2])
        self.h.process({'type':'game_event','name':'snd_mash_jimmybar_pressed'},2.3)
        self.assertEqual(self.h.jimmy.next_trigger,'lt')
        self.assertEqual(self.h.jimmy._current('rt',2.3),8)
        self.h.process(anim('general/sk012_mmax_fby_wi_loot_jimmy_door_exit.ban',2.4,.1,.5,'j'),2.4)
        self.h.process(audio('jimmybar_lockbreak',2.5,call=4,handle=5,call_utc_ms=2500),2.5)
        self.assertIn('Jimmy Bar successful break',self.h.tick(2.60)[2])
    def test_jimmybar_break_listener_is_scoped_and_immediate(self):
        h=HybridEngine(lambda *a,**k:None)
        h.process(audio('insignias_break01',0.5),0.5)
        self.assertFalse(h.jimmy.completion_fired)
        h.process(anim('general/sk012_mmax_fby_wi_loot_jimmy_door.ban',1.0,.5,2.0,'j'),1.0)
        h.process(audio('hinge_break_confirmed',1.2),1.2)
        self.assertTrue(h.jimmy.completion_fired)
        events=h.jimmy.drain_output_events()
        self.assertEqual(events,[('completion',1.2)])
        h=HybridEngine(lambda *a,**k:None)
        h.process(anim('general/sk012_mmax_fby_wi_loot_jimmy_door.ban',1.0,.5,2.0,'j'),1.0)
        h.process({'type':'game_event','name':'fail.jimmybar'},1.1)
        h.process(audio('hinge_break_confirmed',1.2),1.2)
        self.assertFalse(h.jimmy.completion_fired)

    def test_jimmybar_adaptive_motor_translation(self):
        e=Engine(lambda *a,**k:None);e.configure(BASE.copy());e.hardware_channels=2
        e.approved_output=((8,16,0,24),'Jimmy Bar mash pressure',['Jimmy Bar mash pressure']);e.approved_priority=65
        e.approved_candidates=[(65,(8,16,0,24),'Jimmy Bar mash pressure')]
        levels,active=e._approved_levels(1.0)
        self.assertTrue(active);self.assertEqual(levels,(0,0,24,16))
    def test_late_crate_marker_fires_without_additional_delay(self):
        self.h.process(anim('general/sk012_mmax_fby_gn_stomp_low_object_end.ban',1,.75,1.0),1.0)
        self.assertEqual(self.h.crate.at,1.0)
    def test_crate_end_at_threshold_and_abort_is_terminal(self):
        h=HybridEngine(lambda *a,**k:None)
        h.process(anim('general/sk012_mmax_fby_gn_stomp_low_object_into.ban',1.0,.1,1.0),1.0)
        h.process(anim('general/sk012_mmax_fby_gn_stomp_low_object_abort.ban',1.1,.1,1.0),1.1)
        h.process(anim('general/sk012_mmax_fby_gn_stomp_low_object_end.ban',1.2,.75,1.0),1.2)
        self.assertFalse(h.crate.output_events)
        h.process(anim('general/sk012_mmax_fby_gn_stomp_low_object_into.ban',2.0,.1,1.0),2.0)
        h.process(anim('general/sk012_mmax_fby_gn_stomp_low_object_end.ban',2.1,.18,1.0),2.1)
        self.assertEqual(h.crate.drain_output_events(),[('end',2.1)])

    def test_stealth_bonecrack_delay(self):
        self.h.process(anim('combat/armed/sk012_mmax_fby_cu_attack_stealth_strangle_into.ban',1,0,1.0),1.0)
        self.h.process(anim('combat/armed/sk012_mmax_fby_cu_attack_stealth_strangle_start.ban',1.1,.1,1.0),1.1)
        self.h.process(audio('bonecrack_03',1.2),1.2)
        self.assertAlmostEqual(self.h.stealth.snap_at,1.3,places=5)
    def test_new_action_candidates_use_existing_arbiter_priority_stack(self):
        e=Engine(lambda *a,**k:None);e.configure(BASE.copy())
        e.effect(1.0,'Existing finisher owner',0.5,lambda age:(0,0,35,35),99)
        e.approved_output=((100,100,100,100),'Shotgun shot',['Shotgun shot'])
        e.approved_candidates=[(96,(100,100,100,100),'Shotgun shot')]
        custom,claim=e.sample(1.0)
        self.assertTrue(claim)
        self.assertEqual(custom,(0,0,35,35))
        self.assertFalse(e.approved_active)
        e.effects=[]
        e.approved_candidates=[(100,(100,100,100,100),'Stealth strangle final impact')]
        e.approved_output=((100,100,100,100),'Stealth strangle final impact',['Stealth strangle final impact'])
        custom,claim=e.sample(1.0)
        self.assertTrue(claim)
        self.assertEqual(custom,(100,100,100,100))
        self.assertTrue(e.approved_active)

    def test_authored_reservation_suppresses_lower_priority_action_without_queue_entry(self):
        e=Engine(lambda *a,**k:None);e.configure(BASE.copy())
        e.authored_clips={'existing_authored_sequence':2.0}
        e.approved_output=((100,100,100,100),'Evade movement',['Evade movement'])
        e.approved_candidates=[(52,(0,0,12,12),'Evade movement')]
        custom,claim=e.sample(1.0)
        self.assertEqual(custom,(0,0,0,0))
        self.assertFalse(e.approved_active)

    def test_production_engine_receives_approved_shotgun(self):
        e=Engine(lambda *a,**k:None);e.configure(BASE.copy())
        e.anim(anim('combat/armed/sk012_mmax_fby_cu_attack_shotgun_drawn_shoot_fwd_draw.ban',1),1.0)
        e.audio(audio('plr_shotgun_draw',1.01),1.01)
        e.audio(audio('shotgun_fire_default',1.20,call=1,handle=2,call_utc_ms=1200),1.20)
        e.tick(1.20)
        custom,claim=e.sample(1.20)
        self.assertTrue(claim);self.assertEqual(custom,(100,100,100,100))
        out,owner=e.mix(1.20,custom,claim)
        self.assertTrue(any(out));self.assertEqual(owner,'custom')
    def test_production_engine_two_motor_jimmy_mapping(self):
        e=Engine(lambda *a,**k:None);e.configure(BASE.copy());e.hardware_channels=2
        e.approved_output=((8,16,0,24),'Jimmy Bar mash pressure',['Jimmy Bar mash pressure']);e.approved_priority=65
        e.approved_candidates=[(65,(8,16,0,24),'Jimmy Bar mash pressure')]
        custom,claim=e.sample(1.0)
        self.assertTrue(claim);self.assertEqual(custom,(0,0,24,16))
        out,owner=e.mix(1.0,custom,claim)
        self.assertEqual(out,(0,0,24,16))
    def test_boost_haptics_off_preserves_other_driving_feedback(self):
        from settings_panel import select
        e=Engine(lambda *a,**k:None);e.configure(select(dict(BASE,boost_haptics=False),'intended2'))
        e._position('driver',0,'telemetry');e.drive.update({'type':'state','name':'contact_candidate','value':1,'context':'car'},.1)
        e.event({'type':'vehicle_telemetry','id':0,'eligible':True,'details':{'eligible':True,'vehicle_match':True,'vehicle':'car','caller_rva':'0x100','thread_id':1,'event_time_elapsed_ms':100}},.1)
        self.assertNotIn('boost',e.drive.pulses)
        self.assertTrue(e.drive.boost_haptics is False)
        self.assertTrue(e.drive.driving)
    def test_production_occupancy_clears_pending_foot_shotgun(self):
        e=Engine(lambda *a,**k:None);e.configure(BASE.copy());e.position='foot'
        e.anim(anim('combat/armed/sk012_mmax_fby_cu_attack_shotgun_drawn_shoot_fwd_draw.ban',1),1.0)
        e.audio(audio('plr_shotgun_draw',1.01),1.01)
        self.assertTrue(e.approved.shotgun.draw_arms)
        e.position='driver';e.drive.driving=True
        e.audio(audio('shotgun_fire_default',1.10,call=1,handle=2,call_utc_ms=1100),1.10)
        self.assertFalse(e.approved.shotgun.draw_arms)
        e.position='foot';e.drive.driving=False
        e.audio(audio('shotgun_fire_default',1.20,call=3,handle=4,call_utc_ms=1200),1.20)
        self.assertNotIn('Shotgun shot',e.approved.tick(1.20)[2])
    def test_production_engine_jimmybar_pipeline(self):
        e=Engine(lambda *a,**k:None);e.configure(BASE.copy());e.hardware_channels=2
        e.anim(anim('general/sk012_mmax_fby_wi_loot_jimmy_door_rf.ban',2,.1,1.0,'j'),2.0)
        e.audio(audio('01.jimmybar_into',2.05),2.05)
        e.anim(anim('general/sk012_mmax_fby_wi_loot_jimmy_door.ban',2.2,.9,2.0,'j'),2.2)
        e.tick(2.2);custom,claim=e.sample(2.2)
        self.assertTrue(claim);self.assertEqual(custom,(0,0,70,70))
        e.anim(anim('general/sk012_mmax_fby_wi_loot_jimmy_door.ban',2.6,1.3,2.0,'j'),2.6)
        e.event({'type':'game_event','name':'snd_mash_jimmybar_pressed'},2.6)
        e.tick(2.6);custom,claim=e.sample(2.6)
        self.assertTrue(claim);self.assertEqual(custom,(0,0,8,8))
    def test_production_engine_crate_and_stealth_pipeline(self):
        e=Engine(lambda *a,**k:None);e.configure(BASE.copy())
        e.anim(anim('general/sk012_mmax_fby_gn_stomp_low_object_end.ban',1,.75,1.0),1.0)
        e.tick(1.0);custom,claim=e.sample(1.0)
        self.assertTrue(claim);self.assertTrue(any(custom))
        s=Engine(lambda *a,**k:None);s.configure(BASE.copy())
        s.anim(anim('combat/armed/sk012_mmax_fby_cu_attack_stealth_strangle_into.ban',1,0,1.0),1.0)
        s.anim(anim('combat/armed/sk012_mmax_fby_cu_attack_stealth_strangle_start.ban',1.1,.1,1.0),1.1)
        s.audio(audio('bonecrack_03',1.2),1.2);s.tick(1.3)
        custom,claim=s.sample(1.3)
        self.assertTrue(claim);self.assertEqual(custom,(30,30,100,100))
    def test_production_engine_evade_progress_pipeline(self):
        e=Engine(lambda *a,**k:None);e.configure(BASE.copy())
        e.anim(anim('general/sk012_mmax_fby_cu_evade_into_180l.ban',1,.1,1.0),1.0)
        e.tick(1.0);custom,claim=e.sample(1.0)
        self.assertFalse(claim)
        e.anim(anim('general/sk012_mmax_fby_cu_evade_into_180l.ban',1.4,.90,1.0),1.4)
        e.tick(1.4);custom,claim=e.sample(1.4)
        self.assertTrue(claim);self.assertEqual(custom,(0,0,12,12))
    def test_production_engine_bailout_roll_pipeline(self):
        e=Engine(lambda *a,**k:None);e.configure(BASE.copy())
        e.event({'type':'player_vehicle_candidate','inside':True,'details':{'inside':True}},1.0)
        e.event({'type':'game_event','name':'cam.activate.player.driving'},1.0)
        e.anim(anim('vehicle/sk012_mmax_vg_drive_idle.ban',1,.1,1.0,'v'),1.1)
        e.anim(anim('vehicle/sk012_mmax_vg_abandon_driverside.ban',1,.1,1.0,'v'),1.2)
        e.anim(anim('general/sk012_mmax_fby_gn_walk_fwd.ban',1,.1,1.0,'f'),1.3)
        e.audio(audio('npc_bodyroll_dirt',1.4),1.4);e.tick(1.4)
        custom,claim=e.sample(1.4)
        self.assertTrue(claim);self.assertEqual(custom,(0,0,26,12))
    def test_all_three_jimmybar_families_are_recognized(self):
        for family,rf,main in (('door','loot_jimmy_door_rf','loot_jimmy_door'),('bunker','jimmy_bunker_rf','jimmy_bunker'),('low_object','jimmy_bunker_low_rf','jimmy_bunker_low')):
            h=HybridEngine(lambda *a,**k:None)
            h.process(anim(f'general/sk012_mmax_fby_wi_{rf}.ban',1,.1,1.0,family),1.0)
            h.process(audio('01.jimmybar_into',1.05),1.05)
            h.process(anim(f'general/sk012_mmax_fby_wi_{main}.ban',1.2,.9,2.0,family),1.2)
            self.assertIn('Jimmy Bar RF insertion',h.tick(1.2)[2],family)
    def test_stealth_tension_maps_to_two_main_motors(self):
        e=Engine(lambda *a,**k:None);e.configure(BASE.copy());e.hardware_channels=2
        e.approved_output=((8,9,0,0),'Stealth strangle tension',['Stealth strangle tension']);e.approved_priority=25
        e.approved_candidates=[(25,(8,9,0,0),'Stealth strangle tension')]
        levels,active=e._approved_levels(1.0)
        self.assertTrue(active);self.assertEqual(levels,(0,0,8,9))
    def test_strangle_setting_disables_new_and_old_completion(self):
        e=Engine(lambda *a,**k:None);e.configure(dict(BASE,strangle=False))
        e.approved_output=((30,30,100,100),'Stealth strangle final impact',['Stealth strangle final impact'])
        e.approved_priority=100
        levels,active=e._approved_levels(1.0)
        self.assertFalse(active);self.assertEqual(levels,(0,0,0,0))
    def test_legacy_lab_crate_and_strangle_output_can_be_retired(self):
        from calculated import Lab
        lab=Lab();lab.crate_enabled=False;lab.crate.sample=lambda now:(100,100,100,100)
        self.assertEqual(lab.effects(1.0,False),(0,0,0,0))
        lab.stealth.enabled=False;lab.stealth.group='strangle';lab.stealth.snap_at=1.0
        self.assertEqual(lab.stealth.sample(1.0,None),(0,0,0,0))
    def test_audio_forwarding_candidates(self):
        self.assertTrue(forwardable_audio({'name':'shotgun_fire_default','result':0},set()))
        self.assertTrue(forwardable_audio({'name':'01.jimmybar_into','result':0},set()))
        self.assertTrue(forwardable_audio({'name':'jimmybar_lockbreak','result':0},set()))

if __name__=='__main__':unittest.main()
