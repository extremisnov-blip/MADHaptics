import unittest
from Integration_Checks import engine,play,D,frame,sound,move,gain,ZERO
from Contact_Checks import sequence
from MaxObserver.audio_forward import forwardable_audio,BOOST_START,FLARE_FIRE
from integration import BOOST

class Extra(unittest.TestCase):
    def test_flare(self):
        e=engine()
        for n in ('max_equipment.flaregun.enable_call_for_car','Flare_Launch','snd_npc_flare_fire_01','sm2020_useflare_10_max'):
            sound(e,n,1)
        play(e,'animations/characters/mmax/general/sk012_mmax_fby_gn_flare_shoot_full.ban',1)
        self.assertEqual(frame(e,1.01),ZERO)
        n='Weapons/used/'+FLARE_FIRE+'.wav'
        self.assertTrue(forwardable_audio(dict(name=n,result=0),set()))
        sound(e,n,1.1)
        sound(e,FLARE_FIRE,1.11)
        self.assertEqual(frame(e,1.12),(25,90,30,65))
        self.assertEqual(len([x for x in e.effects if x[4]=='Flare signal fire']),1)
    def test_trigger_disable(self):
        e=engine(movement_triggers='off')
        sound(e,FLARE_FIRE,1)
        self.assertEqual(frame(e,1.01),(0,0,30,65))
    def test_boost(self):
        for n in BOOST_START:
            e=engine()
            play(e,D)
            self.assertTrue(forwardable_audio(dict(name=n,result=0),set()))
            sound(e,n,1.05)
            self.assertNotIn('boost',e.drive.pulses)
            e.native(4000,0,1.12)
            self.assertEqual(frame(e,1.13)[2:],(100,100))
            self.assertFalse(e.drive.pulse('boost',BOOST,1.14,.6))
    def test_reject(self):
        for mode in ('foot','old','stop','steady','duplicate'):
            e=engine()
            if mode!='foot':play(e,D)
            if mode=='steady':e.native(8000,0,1.01)
            if mode=='duplicate':e.drive.pulse('boost',BOOST,1.01,.6)
            sound(e,'snd_eng_boost_start',1.04)
            if mode=='stop':sound(e,'snd_eng_boost_stop',1.06)
            e.native(8000,0,1.30 if mode=='old' else 1.1)
            if mode=='duplicate':self.assertEqual(e.drive.pulses['boost'][0],1.01)
            else:self.assertNotIn('boost',e.drive.pulses)
    def test_melee(self):
        for i in (17,18):
            e=engine()
            move(e,i,1)
            e.native(65535,0,1.03)
            x=frame(e,1.08)
            self.assertEqual(x[2],100)
            self.assertGreater(x[3],0)
    def test_tail(self):
        e,t=sequence('execution')
        gain(e,t)
        play(e,e.grand['path'],t+.32,e.grand['clock']+.32)
        e.native(65535,0,t+.45)
        self.assertLess(frame(e,t+.49)[2],100)
        self.assertLess(frame(e,t+.51)[2],100)
        e.native(0,0,t+.52)
        e.native(65535,0,t+.53)
        x=frame(e,t+.54)
        self.assertEqual(x[2],100)
        self.assertGreater(x[3],0)
        e.effect(t+.55,'Grand · new sequence',1,lambda a:ZERO,110)
        self.assertEqual(frame(e,t+.56),ZERO)
    def test_late_audio(self):
        for gap in (60,-30,230):
            e=engine()
            play(e,D)
            e.native(13045,0,1.064,1000+gap)
            e.audio(dict(name='rammerhead_boost',result=0,identity_route='event_getInfo',call_utc_ms=1000),1.092)
            self.assertEqual('boost' in e.drive.pulses,gap==60)
