import unittest
import FinalTest
from Integration_Checks import engine,frame,play
from arena_combat import GIMP
from calculated import Lab,wanted_audio
from crate25 import PREFIX
from MadMax_HapticArbiter_Capture import Vehicle,landing_profile,segment

def drive(speed=22,throttle=200,boost=0):
    v=Vehicle(speed_feedback=True)
    v.strong_ramming=True
    v.mode(True)
    v.update(dict(type='input',rt=throttle,lt=0),1)
    for name,value in [('gear',2),('contact_candidate',1),('boost',boost),('rpm',.6)]:
        v.update(dict(type='state',name=name,value=value,context='car'),1)
    v.update(dict(type='motion_speed_candidate',context='car',value=speed),1)
    return v

class Impacts(unittest.TestCase):
    def test_ram_levels(self):
        for speed,boost,gain in [(10,0,.25),(20,0,.6),(30,0,1),(22,1,1)]:
            v=drive(speed,220,boost)
            v.ram(1.02)
            self.assertEqual(v.ram_ratio,gain)
            self.assertEqual(sum(row[0] for row in v.pulses['ram'][1]),1800)
            if gain==1:self.assertEqual(v.pulses['ram'][1],landing_profile(.20))

    def test_no_ram(self):
        for v in [drive(6),drive(27,0),drive(24)]:
            if v.ram_speed[-1][1]==24:v.airborne=True
            v.ram(1.01)
            self.assertNotIn('ram',v.pulses)
        v=drive()
        v.ram(2)
        self.assertNotIn('ram',v.pulses)
        v=drive()
        v.gear=-1
        v.ram(1.01)
        self.assertNotIn('ram',v.pulses)

    def test_promotion_no_restart(self):
        v=drive()
        v.ram(1)
        v.ram_loss(1.12,5)
        v.ram(1.15)
        self.assertEqual(v.ram_ratio,1)
        self.assertEqual(v.pulses['ram'][0],1)
        v.mode(False)
        self.assertFalse(v.ram_speed)
        self.assertNotIn('ram',v.pulses)

    def test_collision_merge(self):
        v=drive()
        v.ram(1)
        v.pulse('collision',[(200,40,40,40,40)],1)
        v.motor(1.06)
        self.assertEqual(v.protected_impacts,(60,60,60,60))

    def test_boost_keeps_ram(self):
        v=drive(35,240,1)
        v.new_driving=True
        v.drive_texture.boost_at=1
        v.ram(1)
        self.assertEqual(v.motor(1.08),(100,100,100,100))

    def test_gimp_blend(self):
        e=engine()
        for t,c in [(1,.633),(1.02,.666),(1.137,.00033),(1.18,.067)]:
            play(e,'animations/characters/mmax/combat/unarmed/'+GIMP+'.ban',t,c,.66667)
        self.assertEqual(e.arena.catch,1.137)
        self.assertEqual(frame(e,1.19),(100,100,0,100))

    def test_crate_chain(self):
        lab=Lab()
        for i,(phase,level) in enumerate([('into',20),('loop',25),('loop',25),('end',35)]):
            for c in (.05,.35,.56,.70,.76):
                t=1+.75*i+c
                lab.crate.pose(PREFIX+phase,c,t)
            self.assertEqual(lab.crate.power,level)
            self.assertEqual(lab.effects(lab.crate.at,False),(level,)*4)
        lab.crate.pose(PREFIX+'abort',0,t+.02)
        self.assertIsNone(lab.crate.sample(t+.03))

    def test_crate_audio(self):
        lab=Lab()
        name='snd_plr_kick_wooden_crate_loop'
        self.assertTrue(wanted_audio(name))
        def cue(t):
            lab.observe(dict(type='field_audio',result=0,paused=False,name=name),t,t)
        cue(1)
        self.assertIsNone(lab.crate.sample(1))
        lab.crate.pose(PREFIX+'loop',.4,2)
        cue(2.02)
        self.assertEqual(lab.crate.sample(2.02),(25,)*4)
        cue(2.06)
        lab.crate.pose(PREFIX+'loop',.6,2.2)
        self.assertEqual(lab.crate.at,2.02)
