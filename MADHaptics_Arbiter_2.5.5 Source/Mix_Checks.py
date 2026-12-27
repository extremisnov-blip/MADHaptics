import unittest
from Integration_Checks import engine,play,D,frame,sound,ZERO
from MaxObserver.blast_cues import PRIMARY,SUPPORT
from MaxObserver.audio_forward import forwardable_audio

class Mixing(unittest.TestCase):
    def test_whitelist(self):
        for n in PRIMARY|SUPPORT:
            self.assertTrue(forwardable_audio(dict(name=n.upper()+'.wav',result=0),set()))
            for order in (0,1):
                e=engine()
                e.effect(1,'08 basic test',2,lambda a:ZERO,99)
                if order:sound(e,n,1.05)
                e.native(65535,0,1.1)
                if not order:sound(e,n,1.15)
                self.assertEqual(frame(e,1.16)[2],100 if n in PRIMARY else 0,n)
                e.native(0,0,1.17)
                e.native(65535,0,1.18)
                self.assertEqual(frame(e,1.19),ZERO)
    def test_stale(self):
        e=engine()
        e.effect(1,'08 basic test',3,lambda a:ZERO,99)
        e.native(34000,0,1.02)
        e.native(30000,0,1.5)
        sound(e,'vehicle_explodes',1.51)
        self.assertEqual(frame(e,1.52),ZERO)
        e.native(62000,0,1.54)
        self.assertGreater(frame(e,1.55)[2],90)
        e.native_enabled=False
        self.assertEqual(frame(e,1.56),ZERO)
    def test_route(self):
        for cfg in ({},{'redirect':'off'},{'impulses':'off'}):
            e=engine(**cfg)
            play(e,D)
            e.side_hold=True
            e.native(30000,50000,1.01)
            sample=(0,0,60,40)
            out=e.mix(1.02,sample,True)[0]
            self.assertEqual(out,(0 if cfg else 14,0,60,76))
            self.assertEqual(e.mix(1.04,(10,0,60,40),True)[0][0],0 if 'impulses' in cfg else 10)
            e.side_hold=False
            self.assertEqual(e.mix(1.05,sample,False)[0][:2],(0,0))
    def test_real_side(self):
        e=engine()
        play(e,D)
        e.side_hold=True
        e.side_start=1
        e.native(6000,3500,6)
        self.assertEqual(e.mix(6,*e.sample(6))[0],(3,2,20,10))
        e.combat_hint_at=6
        self.assertEqual(e.mix(6.01,*e.sample(6.01))[0],(3,2,20,10))  # combat hint alone cannot mute routing
    def test_fade(self):
        e=engine()
        play(e,D)
        e.drive.motor=lambda t:(0,80,42,15)
        def run(i):return e.mix(1+i*.01,*e.sample(1+i*.01))[0]
        self.assertEqual(run(0),(0,80,8,15))
        play(e,'animations/characters/mmax/vehicle/combat/sk012_mmax_fby_vc_sigv_seat_r_shotgun_aim_fwd.ban',1.01)
        fade=[run(i)[1] for i in range(1,22)]
        self.assertEqual(fade,sorted(fade,reverse=True))
        self.assertEqual(fade[-1],0)
        e.pulse(1.22,'Audio retract · test',(0,0,82,82),.065,.24,90)
        self.assertEqual(run(22),(0,0,82,82))
        self.assertFalse(any(run(i)[1] for i in range(23,52)))
        back=[run(i)[1] for i in range(52,96)]
        self.assertEqual(back,sorted(back))
        self.assertEqual(back[-1],80)
    def test_movement(self):
        e=engine()
        e.pulse(1,'Evade movement',(0,0,12,12))
        e.native(65535,0,1.01)
        self.assertEqual(frame(e,1.02)[2],100)
        sound(e,'max_hit_by_car_17',1.06)
        self.assertEqual(frame(e,1.07)[3],78)
