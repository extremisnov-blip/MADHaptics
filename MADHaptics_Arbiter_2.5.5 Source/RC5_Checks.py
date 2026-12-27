import unittest
from unittest.mock import patch
from types import SimpleNamespace
from Integration_Checks import engine,play,D,F
from Experimental_Checks import engine as hardware,opts
from new_driving import DriveTexture,Feather,SHIFT_PEAKS
from settings_panel import BASE,read_profile
import experimental_output as hw
from food25 import bugs
from languages import PACKS

class RefinementRC5(unittest.TestCase):
    def test_depth_speed_and_cap(self):
        for delta,peak in [(30,0),(50,8),(100,16),(150,25),(200,40),(255,40)]:
            f=Feather()
            f.sample(0,255)
            f.sample(.1,0)
            self.assertEqual(f.sample(.13,delta),peak)
        f=Feather()
        f.sample(0,225)
        f.sample(.1,0)
        self.assertLess(max(f.sample(.1+i*.01,5*i) for i in range(1,41)),40)

    def test_half_and_rapid_pedal(self):
        f=Feather()
        self.assertFalse(any(f.sample(i*.01,125+i%9) for i in range(100)))
        self.assertEqual(f.sample(1,65),0)
        self.assertEqual(f.sample(1.05,165),16)
        f.sample(1.08,65)
        self.assertEqual(f.sample(1.12,165),0)
        f.sample(1.16,65)
        self.assertEqual(f.sample(1.20,165),16)
        self.assertEqual(f.sample(1.6,165),0)

    def test_launch_and_shifts(self):
        d=DriveTexture()
        d.live_mode=True
        d.strong_climb=True
        def sample(t,g,rt=240,shift=False):
            return d.sample(t,g,(0,rt),15,True,shift,strength='recommended')
        for g,peak in enumerate(SHIFT_PEAKS,1):
            if g>1:sample(g-.2,g,shift=True)
            self.assertEqual(sample(g,g)[:2],(peak,peak))
            for i in range(1,7):sample(g+i*.1,g)
            if g>1:self.assertGreater(d.strong_fraction,0)
        sample(5.7,5,20)
        sample(5.78,5,220)
        self.assertIsNone(d.kick_at)
        self.assertEqual(d.feather_level,40)
        sample(5.81,5,220,True)
        self.assertEqual(d.feather_level,0)

    def test_steady_pressure_speed_drop(self):
        d=DriveTexture()
        d.live_mode=True
        for i,s in enumerate((14,15,11,11,13,16)):
            d.sample(i*.1,3,(0,128),s,True,strength='recommended')
            self.assertIsNone(d.kick_at)
            self.assertEqual(d.feather_level,0)

    def test_harpoon(self):
        e=engine()
        e.configure(BASE)
        play(e,D)
        def anim(t,name):
            e.anim(dict(clip_paths=['/chumbucket/harpoon_'+name+'.ban']),t)
        e.request_open=True
        e.request_at=1
        anim(1.02,'reload')
        e.mix(1.03,*e.sample(1.03))
        self.assertFalse(e.focused)
        anim(1.2,'equip')
        for i in range(1,11):anim(1.2+.35*i,'idle_add')
        self.assertGreater(e.aim_until,4.7)
        anim(4.7,'unequip')
        anim(4.8,'idle_add')
        self.assertLess(e.aim_until,4.8)
        anim(5,'equip')
        anim(5.1,'fire_fwd')
        self.assertLess(e.aim_until,5.2)
        anim(6,'equip')
        self.assertLess(e.aim_until,6.7)

    def test_stomp_interruption(self):
        e=engine()
        play(e,F)
        e.effect(1,'Grand · heavy impact',.8,lambda a:(80,)*4,90)
        e.audio(dict(name='max_hit_by_car_03',result=0,identity_route='sound_getName',paused=False),1.2)
        e.observe_adrenaline(dict(clip_paths=['/mmax/sk012_mmax_fby_cu_react_hit_car_back.ban']),1.3)
        e.tick(1.31)
        self.assertEqual(e.adrenaline.heart['source'],'vehicle reaction')
        self.assertFalse(e.special(1.31))
        self.assertEqual(sum(x[4]=='Max struck by vehicle' for x in e.effects),1)

    def test_reentry(self):
        e=engine()
        e._position('driver',0,'test')
        self.assertLess(e.repair_after,0)
        e.repair_start=.1
        e._position('foot',.2,'test')
        e._position('driver',1,'test')
        self.assertEqual(e.repair_after,3)
        for i in range(22):
            t=1+i*.1
            play(e,'/chumbucket/hood_repair_idle.ban',t,clock=.1*i)
            e.tick(t)
            if t<3:self.assertIsNone(e.repair_start)
        self.assertEqual(e.repair_start,3)

    def test_zipline_modes(self):
        e=engine()
        self.assertEqual([e.interaction_values('zipline',t)[0] for t in (0,12,20)],[5,30,30])
        e.configure(dict(BASE,strong_zipline='on'))
        self.assertEqual(e.interaction_values('zipline',7),(50,50,0,0))
        e.configure(dict(BASE,zipline='off',strong_zipline='on'))
        e.interaction_phase('zipline','start',1,4)
        self.assertIsNone(e.interaction)
        for pack in PACKS.values():
            for label in ('Zipline vibrations','Stronger zipline effect'):
                self.assertTrue(pack['strings'][label])

    def test_squeeze(self):
        e=engine()
        e.experiment['squeeze']=dict(last=1.,clock=.4,dur=4.)
        self.assertEqual(e.sample(1.)[0],bugs[250])
        self.assertTrue(all(sum(v)<=1 for v in bugs))
        self.assertFalse(any(e.sample(2.)[0]))

    def test_default_routes_and_optouts(self):
        for k in ('translate','pads','adaptive','shifts'):
            self.assertTrue(BASE[k])
            self.assertFalse(read_profile(dict(BASE,**{k:False}))[k])
        with patch('minput.XInputRoute') as x,patch.object(hw,'Pads',side_effect=OSError()):
            self.assertIs(hw.open_route(opts('steam_controller')),x.return_value)
            x.return_value.close.assert_not_called()

    def test_adaptive_boost_priority(self):
        e=hardware()
        e.drive.live_mode=True
        e.drive.trigger_gain=1
        e.drive.drive_texture=SimpleNamespace(boost_status='steady')
        e.road_triggers=(32,32)
        d=hw.Driving(opts())
        a=d.frame(e,1,hw.ZERO)[1]
        e.drive.gear=2
        self.assertNotEqual(a,hw.OFF)
        self.assertEqual(d.frame(e,1.04,hw.ZERO)[1],a)
        e.drive.airborne=True
        self.assertEqual(d.frame(e,1.06,hw.ZERO)[1],hw.OFF)
