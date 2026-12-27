import unittest
import FinalTest
import settings_panel as prefs
from Integration_Checks import engine,frame
from Combat_Checks import play,sound,game
from arena_combat import SHIV,GIMP,DOG,ZERO
from MaxObserver.audio_forward import forwardable_audio

def clip(e,name,t,c=0,d=6):
    play(e,'animations/characters/mmax/combat/unarmed/'+name+'.ban',t,c,d)

FRONT=next(x for x in DOG if 'topdog_front' in x)
class ArenaTests(unittest.TestCase):
    def test_pair(self):
        e=engine()
        clip(e,GIMP,1)
        self.assertEqual(frame(e,1),(100,100,0,100))
        self.assertEqual(frame(e,1.12),(5,5,0,0))
        self.assertEqual(frame(e,1.47),ZERO)
        sound(e,'fr_combat_body_ground_impact_05',1.48)
        self.assertEqual(frame(e,1.49),ZERO)
        sound(e,'excl_npc_feral2_hit_front_heavy_02',1.7)
        sound(e,'fr_combat_body_ground_impact_04',1.702)
        self.assertEqual(frame(e,1.71),(0,0,90,90))
        self.assertEqual(frame(e,1.8),ZERO)

    def test_expiry(self):
        e=engine()
        clip(e,GIMP,1)
        sound(e,'scav_foley_bodyroll',3.1)
        sound(e,'fr_combat_body_ground_impact_02',3.11)
        self.assertIsNone(e.arena.sample(3.12))

    def test_counter_options(self):
        for option,gain in [('off',0),('50%',50),('75%',75)]:
            e=engine(counter=option)
            clip(e,GIMP,1)
            self.assertEqual(frame(e,1),(gain,gain,0,gain))

    def test_enemy_only(self):
        e=engine()
        clip(e,GIMP.replace('sk012_mmax','sk011_gimp'),1)
        sound(e,'snd_topdog_killmove_groundslam',1.2)
        self.assertIsNone(e.arena.sample(1.2))

    def test_saved_and_exported(self):
        import tempfile,asi_config,json
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'settings.json'
            cfg=dict(prefs.BASE,topdog=False)
            prefs.save(cfg,path)
            self.assertFalse(prefs.read_profile(json.loads(path.read_text()))['topdog'])
            ini=path.with_suffix('.ini')
            asi_config.export(ini,cfg)
            self.assertNotIn('topdog=',ini.read_text())
            self.assertEqual(asi_config.read(ini),prefs.BASE)

    def test_switch(self):
        self.assertTrue(prefs.read_profile({'food':True})['topdog'])
        self.assertFalse(prefs.read_profile(prefs.public(dict(prefs.BASE,topdog=False)))['topdog'])
        e=engine(topdog=False)
        clip(e,FRONT,1)
        self.assertIsNone(e.arena.sample(1))

    def test_hum(self):
        for p in (FRONT,FRONT.replace('front','rear'),SHIV):
            e=engine()
            clip(e,p,1)
            self.assertEqual(frame(e,1),(80,80,80,80))
            sound(e,'snd_topdog_footsteps_01',1.07)
            self.assertEqual(frame(e,1.08),ZERO)
            sound(e,'snd_plr_charge_weapon',1.1)
            for i in range(52):
                t=1.1+i/10
                clip(e,p,t,t-1)
                if i in (10,25):
                    sound(e,'snd_topdog_killmove_groundslam',t)
                    self.assertEqual(frame(e,t),(75,75,85,85))
                elif i%10==0:self.assertEqual(frame(e,t),(5-i//10,)*2+(0,0))
            self.assertIsNone(e.grand)

    def test_once(self):
        e=engine()
        clip(e,SHIV+'_into',1,0,.3)
        sound(e,'snd_knife_woosh_light',1.05)
        clip(e,SHIV,1.25)
        self.assertEqual(frame(e,1.25),(5,5,0,0))
        sound(e,'snd_shiv_hit_stab_single_01',1.35)
        sound(e,'knife_hit_stab',1.39)
        self.assertEqual(frame(e,1.43),(5,5,0,0))

    def test_closer(self):
        e=engine()
        clip(e,FRONT,1,0,1)
        e.native(34000,0,1.1)
        self.assertIsNotNone(e.arena.dog)
        e.native(0,0,1.2)
        for i in range(1,10):clip(e,FRONT,1+i/10,i/10,1)
        e.native(34000,0,1.91)
        self.assertEqual(frame(e,1.92),(100,100,100,100))
        clip(e,FRONT,1.93,.93,1)
        self.assertIsNone(e.arena.sample(2.04))

    def test_stop(self):
        e=engine()
        clip(e,FRONT,1,0,.3)
        sound(e,'plr_charge_weapon',1.05)
        self.assertEqual(frame(e,1.29),ZERO)
        self.assertIsNone(e.arena.sample(1.31))
        clip(e,SHIV,2)
        game(e,'ply.on.damage',2.01)
        self.assertIsNone(e.arena.sample(2.02))

    def test_projection(self):
        e=engine(output='adapt')
        clip(e,FRONT,1)
        sound(e,'plr_charge_weapon',1.03)
        self.assertEqual(frame(e,1.1),(0,0,0,5))
        e=engine(combat_triggers='off')
        clip(e,FRONT,1)
        self.assertEqual(frame(e,1),(0,0,80,80))

    def test_audio(self):
        for n in ('snd_topdog_killmove_groundslam','scav_foley_bodyroll','excl_npc_feral3_hit_back_heavy_01'):
            self.assertTrue(forwardable_audio(dict(name=n,result=0,paused=False),set()))
            self.assertFalse(forwardable_audio(dict(name=n,result=0,paused=True),set()))
