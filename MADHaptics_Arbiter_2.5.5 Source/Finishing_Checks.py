"""Offline finishing contacts and native overlap. No device writes."""
import unittest
from Integration_Checks import engine,play,pick,frame
from Integration_253_Checks import audio
from settings_panel import BASE, public, read_profile
from languages import PACKS
from desktop import HELP

SHIV='combat_shiv_kneeling_front_kill'
BREAK='2h_attack_sweep_light_lf_breakage'

def finish(name=SHIV,offset=-.097,**settings):
    e=engine(**settings)
    play(e,pick(name))
    if offset<0:e.native(15710,5919,1.5+offset)
    if e.grand['family']=='shiv':e._shiv_complete(1.5,'fixture')
    else:e._close(1.5,'fixture')
    if offset>=0:e.native(15710,5919,1.5+offset)
    return e

class Finishing(unittest.TestCase):
    def test_old_profile_and_switch(self):
        old=public(BASE)
        old.pop('stronger_final_blows')
        self.assertTrue(read_profile(old)['stronger_final_blows'])
        self.assertFalse(read_profile(public(dict(BASE,stronger_final_blows=False)))['stronger_final_blows'])
        for pack in PACKS.values():
            for key in ('Stronger Final Blows',HELP['stronger_final_blows']):
                self.assertTrue(pack['strings'][key])

    def test_capture_offsets_and_late_requests(self):
        for dt in (-.150,-.097,-.071,-.066,-.059,-.050,-.019,-.012,.002,.150):
            e=finish(offset=dt)
            e.native(10000,3000,1.805)
            self.assertEqual(frame(e,1.81),(0,0,15,5),dt)
        for dt in (-.151,.151):
            e=finish(offset=dt)
            e.native(10000,3000,1.805)
            self.assertFalse(any(frame(e,1.81)))

    def test_disable_and_stale(self):
        e=finish(stronger_final_blows=False)
        e.native(15000,5000,1.81)
        self.assertFalse(any(frame(e,1.82)))
        self.assertFalse(any(frame(finish(),1.82)))

    def test_neutral_cannot_resume(self):
        e=finish()
        self.assertEqual(frame(e,1.51),(48,48,100,100))
        e.native(0,0,1.54)
        e.native(55000,55000,1.55)
        e.native(35000,35000,1.8)
        self.assertFalse(any(frame(e,1.81)))

    def test_two_motor_max_and_protected_start(self):
        e=engine()
        e.hardware_channels=2
        play(e,pick(SHIV))
        e.native(15710,5919,1.04)
        self.assertEqual(e.mix(1.05,(0,0,0,0),True)[0],(0,0,0,0))
        e._shiv_complete(1.10,'fixture')
        self.assertEqual(frame(e,1.11),(0,0,100,100))
        e.native(10000,3000,1.41)
        self.assertEqual(frame(e,1.42),(0,0,15,5))

    def test_suplex_and_elbow(self):
        e=finish('fury_suplex',stronger_final_blows=False)
        for age,v in [(.01,(82,0,100,0)),(.15,(0,82,0,100)),(.30,(100,)*4),(.635,(50,)*4),(.95,(0,)*4)]:
            self.assertEqual(frame(e,1.5+age),v)
        e=finish('attack_close_3_heavy_elbowdrop_rf_lh',stronger_final_blows=False)
        self.assertEqual(frame(e,1.51),(0,0,95,95))
        self.assertFalse(any(frame(e,1.98)))

    def test_distinct_shiv_envelopes(self):
        for name,end,peak in [(SHIV,.275,48),('combat_counter_disarm_reversal_shiv_l_v2',.325,55)]:
            e=finish(name,stronger_final_blows=False)
            self.assertEqual(frame(e,1.51),(peak,peak,100,100))
            self.assertGreater(frame(e,1.5+end-.02)[2],0)
            self.assertFalse(any(frame(e,1.5+end+.01)))

    def test_weapon_break_scope(self):
        e=engine()
        e.audio(audio('weapon_break',1),1)
        self.assertFalse(any(frame(e,1.01)))
        play(e,pick(BREAK),1.08)
        self.assertEqual(frame(e,1.09),(100,)*4)
        play(e,pick(BREAK),1.15,.1)
        self.assertEqual(e.break_hit,1.08)
        self.assertFalse(any(frame(e,1.66)))

    def test_weapon_pair_both_orders(self):
        for audio_first in (True,False):
            e=engine()
            play(e,pick('2h_attack_sweep_light_rf'))
            def cue(t):e.audio(audio('weapon_break',t),t)
            def contact(t):e.weapon_chain_hit(17,t)
            a,b=(cue,contact) if audio_first else (contact,cue)
            a(1.08);b(1.10)
            play(e,pick(BREAK),1.17)
            self.assertEqual(e.break_hit,1.10)
            self.assertEqual(sum(x[4]=='Grand · weapon break' for x in e.effects),1)

    def test_new_move_silences_tail(self):
        e=finish()
        frame(e,1.51)
        play(e,pick('fury_suplex'),1.82,ctrl='B')
        e.native(45000,45000,1.83)
        e.mix(1.83,(0,0,0,0),True)
        self.assertEqual(e.final_blocked,1.5)

    def test_breakage_variants_and_disabled(self):
        from grand_design import CAT
        paths=[p for p in CAT if '/mmax/combat/armed/' in p and '_2h_attack_' in p and p.endswith('_breakage.ban')]
        self.assertGreaterEqual(len(paths),5)
        for path in paths:
            e=engine()
            play(e,path)
            self.assertEqual(frame(e,1.01),(100,)*4)
            e=engine()
            e.set_basic(False)
            play(e,path)
            self.assertLess(e.break_hit,0)

    def test_suplex_sony_and_steam(self):
        from unittest.mock import patch,Mock
        from experimental_output import Sony,Pads,OFF
        for name in ('sense','ds4'):
            with patch('experimental_output.USB.__init__',lambda obj,kind:setattr(obj,'kind',kind)):
                s=Sony(dict(experimental=name,translate=True,adaptive=True,shifts=True))
            e=finish('fury_suplex')
            e.hardware_channels=s.channels
            out=frame(e,1.76)
            s.send=Mock()
            if s.driving:s.live(e,1.76,out)
            else:s.write(out)
            data=s.send.call_args[0][0]
            start=3 if name=='sense' else 4
            self.assertEqual(data[start:start+2],bytes([255,255]))
            if name=='sense':
                for i in (11,22):self.assertNotEqual(data[i:i+11],OFF)
        with patch('experimental_output.USB') as usb:
            usb.return_value.dev.send_feature_report.return_value=65
            xi=Mock()
            p=Pads(xi)
            p.write(frame(finish('fury_suplex'),1.76))
            xi.write.assert_called_with((0,0,100,100))
            self.assertTrue(p.usb.dev.send_feature_report.called)
