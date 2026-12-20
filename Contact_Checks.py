import unittest
from Integration_Checks import engine, play, pick, move, frame, gain, ZERO
import grand_design as g

def sequence(f):
    e=engine()
    p=next(p for p in g.CAT if g.family(p)==f and '_into' not in p and '_end.' not in p)
    play(e,p)
    cue=e.grand['cue']
    for i in range(1,int(cue*10)+1):play(e,p,1+i/10,i/10)
    play(e,p,1+cue,cue)
    return e,1+cue

class Contact(unittest.TestCase):
    def test_mix(self):
        for i,right in [(0,68),(1,80)]:
            for offset in (.01,.04):
                e=engine()
                move(e,i,1)
                if offset>.02:frame(e,1.02)
                e.native(65535,2000,1+offset)
                self.assertEqual(frame(e,1.05),(0,0,100,right))
    def test_wall(self):
        e=engine()
        for t,v in [(1,70),(1.4,85),(1.8,100),(2.2,100),(4,70)]:
            play(e,pick('badwallcombo_start'),t)
            move(e,23,t+.02)
            self.assertEqual(frame(e,t+.05),(v,)*4)
    def test_barge(self):
        for hit in ('native','event','miss'):
            e=engine()
            p=pick('attack_sprint_barge_lf')
            play(e,p,1,.34)
            if hit=='native':e.native(18000,0,1.01)
            if hit=='event':move(e,1,1.01)
            self.assertEqual(frame(e,1.04),ZERO if hit=='miss' else (80,)*4)
            e.native(0,0,1.05)
            if hit!='miss':
                e.native(25000,0,1.06)
                self.assertEqual(len([x for x in e.effects if 'barge' in x[4]]),1)
    def test_fallback(self):
        for f in ('disarm','chain','arm','limb','shiv','execution','stomp','wallslam','fury_suplex','fury_piledriver','fury_fireman','fury_throw','ground_execution','ground_kick','chain_rise','superman','clothesline'):
            with self.subTest(f=f):
                e,t=sequence(f)
                e.native(40000,0,t)
                frame(e,t+.02)
                if f!='clothesline':self.assertFalse(e.grand['closed'])
                frame(e,t+(.04 if f=='disarm' else .09))
                self.assertTrue(e.grand['closed'])
                gain(e,t+.12)
                self.assertEqual(e.grand['hits'],1)
    def test_preferred(self):
        e,t=sequence('disarm')
        e.native(40000,0,t)
        gain(e,t+.01)
        frame(e,t+.1)
        self.assertEqual(e.final_at,t+.01)
        self.assertEqual(e.grand['hits'],1)
    def test_fury(self):
        e,t=sequence('disarm')
        gain(e,t)
        play(e,pick('fury_chain2_backfist'),t+.26,.12)
        move(e,14,t+.29)
        frame(e,t+.32)
        self.assertAlmostEqual(e.last_basic,t+.32)
    def test_dropkick(self):
        e,t=sequence('dropkick')
        e.native(38000,0,t)
        frame(e,t+.09)
        self.assertTrue(e.grand['contact'])
        self.assertFalse(e.grand['closed'])
        e.native(0,0,t+.12)
        play(e,e.grand['path'],t+.34,e.grand['clock']+.34)
        e.native(34000,0,t+.35)
        frame(e,t+.45)
        self.assertTrue(e.grand['landing'])
    def test_cancelled(self):
        e,t=sequence('disarm')
        e.native(42000,0,t)
        e._cancel(t+.01,'interrupted')
        frame(e,t+.10)
        self.assertFalse(any('opposing bursts' in x[4] for x in e.effects))
    def test_early(self):
        e=engine()
        play(e,pick('parry_disarm_bat_l'))
        e.native(65535,65535,1.01)
        self.assertEqual(frame(e,1.12)[2:],(0,0))
        self.assertFalse(e.grand['closed'])
