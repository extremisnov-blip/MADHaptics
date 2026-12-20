"""Offline tests for MADHaptics Final Test 11. No game or controller needed."""
import unittest

import grand_design as design
from combat_cues import LIMB_ACTION, BAT_ACTION

ZERO = (0, 0, 0, 0)


def fresh():
    e = design.Engine(lambda *args, **kw: None)
    e.native_enabled = True
    return e


def pick(suffix):
    return next(p for p in design.CAT if '/mmax/' in p and p.endswith(suffix + '.ban'))


def play(e, path, now=1., clock=.02, duration=3., weight=1., ctrl='A'):
    e.anim(dict(clip_paths=[path], clock_s=clock, duration_s=duration,
                weight=weight, control=ctrl), now)


def advance(e, path, clock):
    play(e, path)
    for i in range(1, int(clock * 10)):
        play(e, path, 1 + i/10, i/10, ctrl='B' if i > 3 else 'A')
    play(e, path, 1 + clock, clock, ctrl='B')
    return 1 + clock


def move(e, number, t):
    e.event(dict(type='combat_move', id=number), t)


def game(e, name, t):
    e.event(dict(type='game_event', name=name), t)


def gain(e, t, number=3):
    game(e, 'fury_gain_' + str(number), t)


def sound(e, name, t):
    e.audio(dict(result=0, paused=False, identity_route='event_getInfo', name=name), t)


def frame(e, t):
    e.tick(t)
    return e.mix(t, *e.sample(t))[0]


class CombatChecks(unittest.TestCase):
    def check_opposed(self, e, t):
        for delay, levels in ((.01, (65, 0, 0, 100)), (.067, ZERO),
                              (.10, (0, 65, 100, 0)), (.14, (75, 75, 100, 100)),
                              (.19, (75, 75, 100, 100))):
            self.assertEqual(frame(e, t + delay), levels)
        tail = frame(e, t + .35)
        self.assertTrue(0 < tail[0] == tail[1] < tail[2] == tail[3] < 100)
        self.assertEqual(frame(e, t + .53), ZERO)

    def test_catalogued_limb_contacts(self):
        paths = [p for p, row in design.CAT.items() if '/mmax/combat/' in p
                 and LIMB_ACTION in row['authored_cue_names'] and 'disarm' not in p]
        self.assertEqual(len(paths), 16)
        self.assertCountEqual([design.family(p) for p in paths], ['arm']*8 + ['limb']*8)
        for p in paths:
            with self.subTest(clip=p):
                action, cue = design.CONTACTS[p]
                self.assertEqual(action, LIMB_ACTION)
                self.assertGreater(cue, .35)
                e = fresh()
                t = advance(e, p, cue)
                self.assertEqual(e.grand['cue'], cue)
                move(e, 22, t)
                gain(e, t+.005)
                gain(e, t+.10, 1)
                self.assertEqual(e.grand['hits'], 1)
                if design.family(p) == 'arm':
                    self.check_opposed(e, t+.005)
                else:
                    self.assertEqual(frame(e, t+.016), (55, 0, 0, 0))
                    self.assertEqual(frame(e, t+.06), (0, 75, 0, 0))
                    self.assertEqual(frame(e, t+.11)[:2], (100, 100))
                    self.assertEqual(frame(e, t+.18), (0, 0, 100, 100))
                    self.assertGreater(frame(e, t+.65)[2], 0)
                    self.assertEqual(frame(e, t+.87), ZERO)

    def test_pressure_and_fallback(self):
        for suffix in ('counter_perfect_r_armbreak_knee','parry_perfect_batstick_vs_punch'):
            p=pick(suffix)
            e=fresh()
            play(e,p,clock=0.)
            self.assertEqual(frame(e,1),(3,3,0,0))
            self.assertEqual(frame(e,1.25),(9,9,0,0))
            play(e,p,1.4,.4)
            sound(e,'plr_bonecrack',1.51)
            self.assertEqual(frame(e,1.52),(3,3,0,0))
            sound(e,'plr_woosh',1.7)
            self.assertEqual(frame(e,1.71),(3,3,0,0))
            self.assertEqual(e.sample(3.71)[0][:2],(50,50))
            e = fresh()
            t = advance(e, p, design.CONTACTS[p][1])
            move(e, 22, t)
            move(e, 22, t+.025)
            e.tick(t+.04)
            self.assertFalse(e.grand['closed'])
            e.tick(t+.07)
            self.assertEqual(e.grand['hits'], 1)

    def test_disarm_both_sides_and_all_gains(self):
        for side in 'lr':
            p = pick('parry_disarm_bat_' + side)
            self.assertEqual(design.CONTACTS[p][0], BAT_ACTION)
            e = fresh()
            e.native(0, 0, .95)
            t = advance(e, p, .9)
            self.assertEqual(frame(e, t), (5, 5, 0, 0))
            move(e, 36, t)
            gain(e, t+.001, 5)
            sound(e, 'plr_attack_release', t+.002)
            self.assertFalse(e.grand['closed'])
            sound(e, 'npc_addons_foley_impact', t+.01)
            e.native(65535, 65535, t+.015)
            gain(e, t+.02)
            self.assertEqual(e.grand['hits'], 1)
            self.check_opposed(e, t+.01)
            for variant in (p, pick('combat_counter_disarm_shiv_' + side)):
                for number in range(1, 5):
                    e = fresh()
                    play(e, variant)
                    gain(e, 1.24, number)
                    self.check_opposed(e, 1.24)

    def test_no_late_fabricated_disarm(self):
        p = pick('parry_disarm_bat_r')
        e = fresh()
        play(e, p)
        sound(e, 'npc_addons_foley_impact', 1.1)
        move(e, 36, 1.2)
        sound(e, 'plr_attack_release', 1.3)
        self.assertFalse(e.grand['closed'])
        gain(e, 1.60)
        self.assertEqual(frame(e, 1.62), ZERO)
        self.assertIsNone(e.grand)

    def test_fast_transition_and_rewind(self):
        p = pick('parry_disarm_bat_l')
        e = fresh()
        t = advance(e, p, 1.1)
        e.pulse(t-.01, 'previous tail', (50, 50, 60, 60), .08, .02, 100)
        gain(e, t)
        play(e, p, t+.02, .04, ctrl='old blend')
        self.assertTrue(e.grand['closed'])
        play(e, pick('brutality_critical_necksnap_back_start'), t+.04)
        self.assertEqual(frame(e, t+.067), ZERO)
        self.assertEqual(frame(e, t+.10), (0, 65, 100, 0))
        self.assertEqual(frame(e, t+.16), (75, 75, 100, 100))

    def test_standing_and_ground_finishes(self):
        paths = [p for p in design.CAT if '/mmax/' in p and 'necksnap' in p
                 and '_into' not in p and '_end.' not in p]
        self.assertEqual(len(paths), 8)
        for p in paths:
            for by_id in (True, False):
                with self.subTest(clip=p, by_id=by_id):
                    e = fresh()
                    t = advance(e, p, .4)
                    if '_start.' in p:
                        play(e, p.replace('_start.', '_end.'), t+.01)
                    if by_id:
                        move(e, 16, t+.02)
                    gain(e, t+.02)
                    self.assertEqual(e.grand['hits'], 1)
                    self.assertEqual(frame(e, t+.03), (30, 30, 100, 100))
                    self.assertEqual(frame(e, t+.07), (0, 0, 100, 100))
                    self.assertEqual(frame(e, t+.10), (10, 10, 100, 100))
                    self.assertEqual(frame(e, t+.60) == ZERO, 'floor' in p)
                    self.assertEqual(frame(e, t+.77), ZERO)

    def test_reversal_and_master_shiv(self):
        for end in ('l', 'r', 'l_v2', 'r_v2'):
            e = fresh()
            p = pick('combat_counter_disarm_reversal_shiv_' + end)
            play(e, p)
            self.assertEqual(e.grand['family'], 'shiv')
            sound(e, 'knife_hit_slice', 1.10)
            master = end.endswith('v2')
            self.assertEqual(frame(e, 1.11), (0, 0, 0, 50) if master else (38, 38, 100, 100))
            self.assertEqual(frame(e, 1.25), ZERO)
            move(e, 31, 1.39)
            gain(e, 1.395)
            self.assertEqual(frame(e, 1.40), (55, 55, 100, 100) if master else (48, 48, 100, 100))
            self.assertEqual(e.grand['hits'], 1)

    def test_melee_double_gain_and_early_interrupt(self):
        p = pick('2h_critical_kneeling_back')
        e = fresh()
        play(e, p)
        gain(e, 1.10, 5)
        self.assertEqual(e.melee['hits'], 0)
        gain(e, 1.20, 1)
        move(e, 34, 1.20)
        gain(e, 1.307)
        self.assertEqual(sum('Melee Fury impact' in x[4] for x in e.effects), 2)
        self.assertIsNone(e.melee)
        e = fresh()
        play(e, p)
        move(e, 34, 1.10)
        gain(e, 2.5)
        self.assertEqual(frame(e, 2.51), ZERO)

    def test_no_ambient_counter_or_enemy_close(self):
        for p in ('a/mmax/combat/counter_ordinary.ban', 'a/enemy/combat/parry_perfect_flying_armbar.ban'):
            e = fresh()
            play(e, p)
            sound(e, 'npc_addons_foley_impact', 1.02)
            move(e, 22, 1.04)
            gain(e, 1.05)
            self.assertIsNone(e.grand)
            self.assertEqual(frame(e, 1.06), ZERO)
        for signal in ('ply.on.damage', 'ply.parry.failed'):
            e = fresh()
            play(e, pick('parry_perfect_counter_throw_knee_arm'))
            game(e, signal, 1.2)
            gain(e, 1.3)
            self.assertEqual(frame(e, 1.31), ZERO)

    def test_ready_and_walls(self):
        e = fresh()
        move(e, 0, 1)
        self.assertEqual(frame(e, 1.01), ZERO)
        game(e, 'ply.counter.ready', 1.2)
        self.assertEqual(frame(e, 1.21), (50, 50, 0, 0))
        game(e, 'ply.limb_breaking_counter.ready', 1.25)
        self.assertEqual(frame(e, 1.60), (100, 100, 0, 0))
        self.assertEqual(frame(e, 1.66), ZERO)
        for family in ('wallslam',):
            e = fresh()
            play(e, next(p for p in design.CAT if design.family(p) == family))
            move(e, 23, 1.05)
            move(e, 24, 1.1)
            expected = (38, 38, 100, 100) if family == 'wallslam' else ZERO
            self.assertEqual(frame(e, 1.12), expected)
            gain(e, 1.13)
            self.assertEqual(frame(e, 1.134), expected)

            if family == 'wallslam':
                self.assertEqual(frame(e, 1.14), (38, 38, 99, 99))

    def test_wrestling_handoffs_and_ground_contacts(self):
        for family, cue in design.LONG.items():
            e = fresh()
            p = next(p for p in design.CAT if design.family(p) == family)
            t = advance(e, p, cue)
            gain(e, t)
            if family == 'fury_throw':
                sound(e, 'fr_combat_body_ground_impact_01', t+.03)
            self.assertEqual(e.grand['hits'], 1, family)
        for p in design.CAT:
            if design.family(p) == 'ground_kick':
                e = fresh()
                play(e, p)
                move(e, 25, 1.2)
                move(e, 26, 1.21)
                gain(e, 1.22)
                self.assertEqual(e.grand['hits'], 1)
                self.assertGreater(frame(e, 1.23)[2], 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
