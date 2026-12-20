import unittest,queue,time
from unittest.mock import Mock
from FinalTest import Runtime
from calculated import Lab
import settings_panel as prefs
from MadMax_HapticArbiter_Capture import BOOST
from reload25 import MARKERS
from x1nput_route import packet
Z=(0,)*4
class Release(unittest.TestCase):
    def runtime(self,**settings):
        r=Runtime(queue.Queue());r.lab=Lab();r.guard=Mock();r.guard.write.side_effect=lambda v:v
        r.engine.configure(dict(prefs.BASE,**settings))
        r.lab.reload_enabled=r.engine.reload_enabled
        r.lab.food_enabled=r.engine.food_enabled
        r.armed_at=0
        return r
    def test_preferences(self):
        for f in (True,False):
            for s in (True,False):
                d=prefs.read_profile(prefs.public(dict(prefs.BASE,food=f,shotgun_reload=s)))
                self.assertEqual((d['food'],d['shotgun_reload']),(f,s))
    def test_profile_boost(self):
        for feel in prefs.FEELS:
            r=self.runtime(**prefs.select(prefs.BASE.copy(),feel))
            d=r.engine.drive;d.mode(True)
            d.pulse('boost',BOOST,1,0,confirmed=True)
            self.assertEqual(d.pulses['boost'][1][0][-1],100 if feel=='legacy' else 97)
    def test_reload(self):
        for i,points in enumerate(MARKERS):
            r=self.runtime()
            name='sk012_mmax_arb_cu_attack_shotgun_reload'+('_sgunv'+str(i) if i else '')
            for j,c in enumerate((*points,0)):
                t=time.monotonic()
                path='animations/characters/mmax/combat/armed/'+name+('_end' if not c else '_start')+'.ban'
                r.feed(dict(type='animation_playback',clip_paths=[path],clock_s=c,duration_s=3.3,weight=1,control='0x1',utc_ms=int(time.time()*1000)))
                r.drain()
                r.write_frame(time.monotonic(),0)
                if j and c:
                    self.assertGreater(r.last_output[2],0)
                    for bus in [1,2]:self.assertGreater(packet(r.last_output,bus)[4],0)
                else:self.assertTrue(all(r.last_output[:2]))
    def test_disable(self):
        r=self.runtime(food=False,shotgun_reload=False)
        for key,c in [('sk012_mmax_arb_cu_attack_shotgun_reload_start',1.4),('sk012_mmax_all_wi_interact_eat_canned_food',3.55)]:
            r.lab.observe(dict(type='animation_playback',clip_paths=['animations/characters/mmax/'+key+'.ban'],clock_s=c),10,10)
            self.assertEqual(r.lab.effects(10),Z)
    def test_audio_and_clock(self):
        l=Lab()
        def audio(t):l.observe(dict(type='field_audio',name='snd_plr_reload_shell',result=0),t,t)
        audio(1);self.assertEqual(l.effects(1),Z)
        key='sk012_mmax_arb_cu_attack_shotgun_reload_start'
        l.reload.pose(key,1.3,2);audio(2.01)
        self.assertEqual(l.effects(2.02)[2],45)
        l.reload.pose(key,1.38,2.08);audio(2.09)
        self.assertEqual(l.effects(2.12),Z)
