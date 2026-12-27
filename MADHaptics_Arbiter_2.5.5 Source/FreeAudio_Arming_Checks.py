"""Regression tests: no unarmed combat audio accents except approved Fury cues."""
import unittest
from combat_design import Engine

class FreeAudioArmingChecks(unittest.TestCase):
    def make_engine(self):
        e=Engine(lambda *a,**k: None)
        e.combat_open=True
        e.combat_hint_at=1.0
        return e

    def audio(self,e,name,t=1.1,route='event_getInfo'):
        e.audio({'result':0,'paused':False,'identity_route':route,'name':name},t)

    def test_unarmed_knife_contact_does_not_create_effect(self):
        e=self.make_engine()
        self.audio(e,'knife_hit_stab')
        self.assertFalse(any(x[4].startswith('Procedural · free ') for x in e.effects))

    def test_unarmed_shiv_contact_does_not_create_effect(self):
        e=self.make_engine()
        self.audio(e,'shiv_givehit_stab')
        self.assertFalse(any(x[4].startswith('Procedural · free ') for x in e.effects))

    def test_unarmed_bonebreak_does_not_create_effect(self):
        e=self.make_engine()
        self.audio(e,'scav_takehit_perf_parry_bonebreak')
        self.assertFalse(any(x[4].startswith('Procedural · free ') for x in e.effects))

    def test_approved_fury_audio_exception_is_preserved(self):
        e=self.make_engine()
        self.audio(e,'snd_hit_impact_fury_throw_01')
        self.assertTrue(any(x[4]=='Procedural · free movement accent' for x in e.effects))

    def test_unarmed_npc_fury_finisher_family_remains_preserved(self):
        e=self.make_engine()
        self.audio(e,'npc_takehit_fury_finisher_2')
        self.assertTrue(any(x[4]=='Procedural · free movement accent' for x in e.effects))

if __name__=='__main__':unittest.main()
