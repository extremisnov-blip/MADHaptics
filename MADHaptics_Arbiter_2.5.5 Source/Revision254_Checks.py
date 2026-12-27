import unittest
from Integration_253_Checks import anim,audio,Engine,BASE,HybridEngine
from calculated import Lab
from traversal import Actions

class Revision(unittest.TestCase):
    def test_retired_crate_does_not_swallow_smashes(self):
        lab=Lab();lab.crate_enabled=False
        for t,p in [(1,70),(1.8,85),(2.6,100)]:
            lab.arm=lab.sound=t
            lab.check_hit(t)
            self.assertEqual(lab.effects(t),(p,)*4)
    def test_balloon(self):
        lab=Lab();lab.crate_enabled=False;lab.tap=1
        self.assertTrue(any(lab.effects(1.023)))
    def test_start_slide_threshold(self):
        for foot in ['lf','rf']:
            a=Actions({});a.audio(None,'plr_slide_down_ladder',1.7)
            name='max_wi_ladder_start_slide_down_'+foot+'.ban'
            for clock,dur in [(0,0),(1.799,2)]:
                a.anim(None,name,1,dict(clock_s=clock,duration_s=dur))
                self.assertLess(a.slide,0)
            a.anim(None,name,2,dict(clock_s=1.8,duration_s=2))
            a.anim(None,'max_wi_ladder_slide_down.ban',2.1,{})
            self.assertEqual(a.slide,2)
    def test_abort_after_end(self):
        e=Engine(lambda *a,**k:None);e.configure(BASE.copy())
        e.anim(anim('general/sk012_mmax_fby_gn_stomp_low_object_end.ban',1,.18,1),1)
        e.audio(audio('plr_kick_wooden_crate_abort',1.001),1.001)
        e.tick(1.002)
        levels,claim=e.sample(1.002)
        self.assertTrue(all(e.mix(1.002,levels,claim)[0]))
    def test_evade_audio_first(self):
        h=HybridEngine(lambda *a,**k:None)
        h.process(audio('plr_foley_evade',1),1)
        for t,p in [(1.05,.1),(1.35,.7),(1.55,.89),(1.90,.94)]:
            h.process(anim('general/sk012_mmax_fby_cu_evade_into_120r.ban',t,p,1),t)
            self.assertEqual('Evade movement' in h.tick(t)[2],p==.89)
    def test_strangle_delay_has_ownership(self):
        e=Engine(lambda *a,**k:None);e.configure(BASE.copy())
        for phase,t in [('into',1.),('start',1.1)]:
            e.anim(anim('combat/armed/sk012_mmax_fby_cu_attack_stealth_strangle_'+phase+'.ban',t,.1,1),t)
        e.audio(audio('bonecrack_03',1.2),1.2)
        self.assertTrue(e.native_special(1.25))
        self.assertTrue(e.native_special(1.31))
        self.assertFalse(e.native_special(3.0))
    def test_no_native_lock_ordinary_interactions(self):
        for family in ('drink','fuel','refill'):
            e=Engine(lambda *a,**k:None);e.configure(BASE.copy())
            e.combat_open=True;e.combat_hint_at=1
            e.interaction={'fam':family}
            self.assertFalse(e.policy(1.1,True)[0])
    def test_single_crate_hit_per_loop_cycle(self):
        h=HybridEngine(lambda *a,**k:None)
        for phase,t,c in [('into',1,.1),('loop',1.4,.34),('loop',1.7,.58)]:
            h.process(anim('general/sk012_mmax_fby_gn_stomp_low_object_'+phase+'.ban',t,c,1),t)
            if t==1.4:h.process(audio('plr_kick_wooden_crate_loop',t),t)
        self.assertEqual(h.crate.drain_output_events(),[('loop',1.4,25)])
    def test_two_shots_without_event_identifiers(self):
        h=HybridEngine(lambda *a,**k:None)
        for t in [1.,3.]:
            h.process(anim('combat/armed/sk012_mmax_fby_cu_attack_shotgun_drawn_shoot_fwd_draw.ban',t),t)
            h.process(audio('plr_shotgun_draw',t+.01),t+.01)
            h.process(audio('shotgun_fire_default',t+.2),t+.2)
            h.process(audio('shotgun_fire_default',t+.202),t+.202)
        self.assertEqual(h.shotgun.fire_count,2)
