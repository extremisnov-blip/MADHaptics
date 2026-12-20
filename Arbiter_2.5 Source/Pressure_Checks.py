import unittest
from Integration_Checks import engine,D,play,frame,game,sound,ZERO
from grand_design import CAT
from refinements import PLATFORM

class PressureTests(unittest.TestCase):
    def test_climb_variants(self):
        paths=[p for p in CAT if '/mmax/' in p and '_wi_platform_' in p]
        self.assertEqual(len(paths),9)
        for p in paths:self.assertIsNotNone(PLATFORM.fullmatch(p.split('/')[-1]))
        for p in paths:
            if 'enter_bottom' not in p:continue
            end=next(x for x in paths if 'exit_still' in x and x.split('_lf')[-1]==p.split('_lf')[-1])
            for cue in ('plr_climb_interaction','snd_plr_climb_interaction','plr_foley_handplant','handplant_climb',None):
                e=engine()
                play(e,p,1,0,1.2)
                if cue:
                    sound(e,cue,1.05)
                    sound(e,cue,1.06)
                    self.assertEqual(frame(e,1.07),(1,1,12,0))
                else:self.assertEqual(frame(e,1.17)[2:],(12,0))
                for j in range(1,5):
                    play(e,p,1+j*.2,j*.2,1.2)
                    frame(e,1+j*.2)
                self.assertEqual(frame(e,1.81),(0,0,0,0) if cue else (1,1,0,0))
                play(e,end,2.05,.02,3)
                self.assertEqual(frame(e,2.15),(0,0,8,0))
                self.assertEqual(frame(e,2.30),(0,0,0,8))
                self.assertEqual(frame(e,2.36),ZERO)
    def test_climb_gating(self):
        p=next(x for x in CAT if '_wi_platform_enter_bottom_lf.ban' in x)
        e=engine()
        sound(e,'plr_climb_interaction',.8)
        self.assertEqual(frame(e,.81),ZERO)
        play(e,p)
        game(e,'ply.on.damage',1.05)
        self.assertFalse(e.platform.live)
        e=engine(climbing='off')
        play(e,p)
        sound(e,'plr_climb_interaction',1.05)
        self.assertEqual(frame(e,1.07),ZERO)
        e=engine()
        play(e,p)
        self.assertEqual(frame(e,1.5),ZERO)
        self.assertFalse(e.platform.live)
    def simulate(self,boost,enabled,high=True):
        e=engine(pressure=enabled,fifth_gear_intensity='conservative')
        outputs={}
        for i in range(1000):
            t=1+i*.02
            if i%5==0:play(e,D,t,.2)
            rising=780<=i<870
            for key,value in [('gear',5),('rpm',.9),('contact_candidate',1),('engine_running',1),('accelerator',1),('boost',int(boost and rising))]:
                e.event(dict(type='weapon_signal_candidate',name='arbiter_vehicle_state',details=dict(state=key,value=value,vehicle='car')),t)
            e.event(dict(type='weapon_signal_candidate',name='player_vehicle_speed',details=dict(value=48 if rising and high else 43,vehicle='car')),t)
            e.pad_sample(dict(lt=0,rt=220),t)
            e.tick(t)
            outputs[i]=e.mix(t,*e.sample(t))[0]
        return outputs
    def test_boost(self):
        for boost in (True,False):
            enhanced=self.simulate(boost,'on')
            stock=self.simulate(boost,'off')
            for i,row in enhanced.items():
                self.assertEqual((row[0],*row[2:]),(stock[i][0],*stock[i][2:]))
                if i<780:self.assertEqual(row,stock[i])
            self.assertEqual(enhanced[779][1],5)
            self.assertGreaterEqual(enhanced[820][1],83)
            self.assertEqual(enhanced[999][1],5)
            self.assertEqual(stock[820][1],5)
        self.assertEqual(self.simulate(True,'on',False)[820][1],5)
