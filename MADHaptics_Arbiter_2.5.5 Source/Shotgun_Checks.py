"""Synthetic input tests, no controller or live game required."""
import unittest
import FinalTest
from Integration_Checks import engine,frame,sound,play,ZERO
from MaxObserver.blast_cues import PRIMARY
BLAST='vehicle_explodes'
ROOT='animations/characters/mmax/combat/armed/sk012_mmax_fbp_cu_attack_shotgun_'
AIM=ROOT+'drawn_aim_timeblend.ban'
SHOT=ROOT+'shoot_fwd_left_high.ban'

class Shotgun(unittest.TestCase):
    def test_native_passthrough_both_orders(self):
        for audio in (.90,1.10):
            e=engine()
            e.effect(.7,'Melee test',7,lambda a:(40,5,10,80),85)
            if audio<1:sound(e,BLAST,audio)
            e.native(32768,16000,1)
            if audio>1:sound(e,BLAST,audio)
            self.assertEqual(e.blast_end,6)
            for t in (1.2,2.8,4,5.999):
                e.native(32768,16000,t)
                self.assertEqual(frame(e,t),(40,5,50,80))
            self.assertEqual(frame(e,6.001),(40,5,10,80))

    def test_native_zero(self):
        e=engine()
        sound(e,BLAST,1)
        self.assertEqual(frame(e,1.01),ZERO)
        e.native(32768,0,1.03)
        self.assertGreater(e.blast_end,6)
        e.native(0,0,1.05)
        self.assertLess(e.blast_end,1.05)
        self.assertEqual(frame(e,1.06),ZERO)

    def test_stale_and_late(self):
        e=engine()
        sound(e,BLAST,1)
        e.native(32768,0,1.2)
        self.assertLess(e.blast_end,1)
        e.native(0,0,1.5)
        e.native(32768,0,2)
        sound(e,BLAST,2.04)
        self.assertEqual(frame(e,2.3),ZERO)

    def test_protected(self):
        e=engine()
        e.effect(1,'Grand · finisher',1,lambda a:(5,5,0,0),100)
        sound(e,BLAST,1.03)
        e.native(65535,65535,1.04)
        self.assertEqual(frame(e,1.05),(5,5,0,0))
        self.assertLess(e.blast_end,1)

    def test_aim_and_quick(self):
        from approved_actions import HybridEngine
        for aimed in (True,False):
            h=HybridEngine(lambda *a,**k:None)
            path='animations/characters/mmax/combat/armed/sk012_mmax_fby_cu_attack_shotgun_drawn_shoot_fwd_draw.ban'
            h.process({'type':'animation_playback','owner':'Max','asset_actor_hint':'Max asset candidate','control':'c','clip_paths':[path],'clock_s':.1,'duration_s':1.0,'weight':1},1.0)
            h.process({'type':'audio_playback','name':'plr_shotgun_draw','identity_route':'event_getInfo','result':0},1.01)
            h.process({'type':'audio_playback','name':'shotgun_fire_default','identity_route':'event_getInfo','result':0,'call':1,'handle':2,'call_utc_ms':1100},1.1)
            levels,owner,names=h.tick(1.1)
            self.assertIn('Shotgun shot',names)
            self.assertEqual(levels,(100,100,100,100))

    def test_no_revival(self):
        e=engine()
        e.effect(1,'Melee test',.1,lambda a:ZERO,85)
        e.native(32000,16000,1.01)
        frame(e,1.02)
        play(e,SHOT,1.13)
        self.assertEqual(frame(e,1.14),ZERO)
        e.native(0,0,1.15)
        e.native(32000,16000,1.16)
        self.assertTrue(any(frame(e,1.17)))

    def test_aim_consumes_only_lt(self):
        for aim in (1.1,1.32,None):
            e=engine()
            e.button(False,1,False,220)
            if aim==1.1:play(e,AIM,aim)
            sound(e,'feral_jump_land',1.30)
            if aim==1.32:play(e,AIM,aim)
            self.assertEqual(frame(e,1.4),ZERO if aim else (0,0,8,8))
            e.button(False,2,False,0)
            e.button(False,3,False,220)
            sound(e,'feral_jump_land',3.1)
            self.assertEqual(frame(e,3.2),(0,0,8,8))

    def test_special_shots(self):
        for name,expected in [('Vehicle shotgun shot',(False,True,False,True)),
                              ('Shotgun execution · closing animation',(True,False,False,False))]:
            e=engine()
            e.pulse(1,name,(100,)*4)
            self.assertEqual(e.policy(1.01,True),expected)
