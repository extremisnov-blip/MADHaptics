import unittest,queue,tempfile,zipfile,json
from pathlib import Path
from unittest.mock import MagicMock
import FinalTest
from calculated import Lab,ZERO,PAIR

class Trials(unittest.TestCase):
    def setUp(self):
        self.lab=Lab()
    def clip(self,k,t=0,c=0):
        self.lab.observe(dict(type='animation_playback',clip_paths=['/mmax/sk012_mmax_fby_wi_'+k+'.ban'],clock_s=c),t,t)
    def audio(self,n,t,paused=False):
        self.lab.observe(dict(type='field_audio',name=n,result=0,paused=paused),t,t)
    def test_trigger_cycle(self):
        for key,pad,i in [('inflate','rt',1),('deflate','lt',0)]:
            self.lab=Lab()
            for t,v in [(0,0),(.1,10),(.3,5),(.6,5)]:
                self.clip('balloon_burner_'+key+'_loop',t)
                self.lab.pad({pad:255},t)
                out=self.lab.effects(t)
                self.assertAlmostEqual(out[i],v)
                self.assertEqual(out[1-i],0)
            self.lab.pad({},.61)
            self.lab.effects(.61)
            self.assertAlmostEqual(self.lab.effects(.75)[i],2)
            self.assertEqual(self.lab.effects(.83),ZERO)
    def test_idle(self):
        self.clip('balloon_burner_idle_loop')
        self.lab.pad({'rt':255},0)
        self.assertEqual(self.lab.effects(.08),ZERO)
        self.clip('balloon_burner_idle_add',.08)
        self.assertEqual(self.lab.effects(.1),ZERO)
        self.assertFalse(self.lab.direction)
    def test_both(self):
        for t,mode,d in [(0,'inflate',1),(.1,'inflate',1),(.3,'deflate',-1),(.44,'idle',0)]:
            self.lab.pad({'rt':255,'lt':255},t)
            self.clip('balloon_burner_'+mode+'_loop',t)
            self.clip('balloon_burner_idle_add',t)
            self.lab.effects(t)
            self.assertEqual(self.lab.direction,d)
    def test_extra_hits(self):
        for t,k,c in [(0,'enter',.767),(1,'exit_fail',.6),(2,'exit',.6),(3,'enter',.12)]:
            self.clip('shotgun_smash_lever_'+k,t,c)
            self.audio('plr_shotgun_smash',t+.01)
            self.audio('snd_shotgun_smash_03',t+.02)
        self.assertEqual(self.lab.count['smash_hit'],4)
    def test_tap(self):
        for k in ('get_in','get_out_left'):
            self.clip('balloon_'+k,1,.2)
            self.assertEqual(self.lab.effects(1.29),ZERO)
            self.assertGreater(self.lab.effects(1.33)[3],0)
            self.assertEqual(self.lab.effects(1.5),ZERO)
    def test_smash(self):
        self.audio('plr_shotgun_smash',0)
        self.assertEqual(self.lab.effects(0),ZERO)
        self.clip('shotgun_smash_lever_action',.5)
        self.audio('snd_shotgun_smash_01',.51,True)
        self.assertEqual(self.lab.effects(.51),ZERO)
        self.audio('snd_shotgun_smash_01',.52)
        self.audio('snd_shotgun_smash_02',.56)
        self.assertEqual(self.lab.count['smash_hit'],1)
        self.assertEqual(self.lab.effects(.53),(70,)*4)
        self.assertEqual(self.lab.effects(.54,True),ZERO)
        self.assertEqual(self.lab.effects(.55),ZERO)
    def test_cruise(self):
        def gear(t,v):
            self.lab.observe(dict(name='arbiter_vehicle_state',details=dict(vehicle=1,state='gear',value=v)),t,t)
        gear(0,4)
        gear(.1,5)
        self.audio(PAIR[0],.12)
        self.assertFalse(self.lab.cruise)
        self.audio(PAIR[1],.125)
        self.assertTrue(self.lab.cruise)
        self.assertEqual(self.lab.effects(.13),ZERO)
        gear(.2,4)
        self.assertFalse(self.lab.cruise)
    def test_mixer_save(self):
        r=FinalTest.Runtime(queue.Queue())
        r.lab=self.lab
        r.guard=MagicMock()
        r.guard.write.side_effect=lambda v:v
        self.clip('shotgun_smash_lever_high_action',10)
        self.audio('plr_shotgun_smash',10.01)
        r.write_frame(10.02,0)
        self.assertEqual(r.last_output,(70,)*4)
        self.lab.note(3611,'over')
        self.assertTrue(self.lab.full)
        with tempfile.TemporaryDirectory() as d:
            with zipfile.ZipFile(self.lab.save(Path(d),0)) as z:
                for line in z.read('trace.jsonl').splitlines():
                    json.loads(line,parse_constant=lambda x:self.fail(x))
