import unittest, io, json, queue
from field08 import Engine
from Combat_Checks import play,pick,frame,move,game,gain,sound,ZERO
from FinalTest import Runtime

def new():
    return Engine(lambda *a,**kw: None)

def wall():
    e=new()
    play(e,pick('badwallcombo_start'))
    return e

def gui(e,name,t):
    e.event(dict(type='direct_gui',name=name),t)

class Trial(unittest.TestCase):
    def test_wall(self):
        for cid in (23,24):
            e=wall()
            play(e,pick('badwallcombo_heavy_start'),1.1)
            self.assertIsNone(e.grand)
            game(e,'FuryEventWallFinisher',1.12)
            gui(e,'guic_ogc_action_wall_finisher',1.13)
            self.assertEqual(frame(e,1.14),ZERO)
            move(e,cid,1.15)
            self.assertEqual(frame(e,1.18),(70,)*4)
    def test_armbar(self):
        e=new()
        p=pick('parry_perfect_flying_armbar')
        previous=0
        for age,expected in [(0,(20,20,35,0)),(.20,(20,20,0,35)),(.75,(35,35,0,0)),(1,(50,50,0,0)),(1.4,ZERO),(1.58,(10,10,60,60))]:
            while age-previous>.08:
                previous+=.075
                play(e,p,1+previous,previous)
            previous=age
            play(e,p,1+age,age)
            self.assertEqual(frame(e,1+age),expected)
        for i in range(3):
            t=2.70+i/3
            play(e,p,t,t-1)
            self.assertEqual(frame(e,t)[2],80)
            self.assertEqual(frame(e,t+.06)[2],0)
    def test_release(self):
        for cid in (0,1):
            e=new()
            p=pick('combat_counter_disarm_reversal_shiv_l_v2')
            play(e,p)
            gain(e,1.25)
            self.assertEqual(e.final_at,1.25)
            play(e,p,1.70,.7)
            move(e,cid,1.749)
            self.assertIsNone(e.pending_hit)
            move(e,cid,1.75)
            play(e,p,1.76,.76)
            self.assertEqual(frame(e,1.78),(0,0,12,68) if cid==0 else (0,0,18,80))
            play(e,pick('fury_piledriver'),1.81)
            self.assertFalse(any(x[4].startswith('08 basic') for x in e.effects))
    def test_expired(self):
        e=new()
        play(e,pick('combat_counter_disarm_reversal_shiv_r_v2'))
        gain(e,1.25)
        e.grand=None
        move(e,1,1.74)
        self.assertIsNone(e.pending_hit)
        move(e,1,1.75)
        self.assertEqual(frame(e,1.78),(0,0,18,80))
    def test_confirmation(self):
        e=new()
        e.drink_input(True,1)
        frame(e,3)
        self.assertIsNone(e.interaction)
        sound(e,'plr_drink_health_start',3.15)
        frame(e,4.5)
        self.assertIsNone(e.interaction)
        sound(e,'plr_cantine_drink_loop',4.51)
        self.assertGreater(frame(e,4.72)[0],0)
        sound(e,'plr_cantine_drink_loop',5.51)
        frame(e,6.1)
        self.assertIsNotNone(e.interaction)
        frame(e,6.91)
        self.assertIsNone(e.interaction)
    def test_drink_cancel(self):
        for reason in ('damage','empty','release','audio'):
            e=new()
            e.drink_input(True,1)
            e.interaction_phase('drink','loop',1.2,2)
            self.assertIsNotNone(e.interaction)
            if reason=='damage':game(e,'ply.on.damage',1.5)
            if reason=='empty':e.event(dict(type='canteen_quantity_verified',value=0),1.5)
            if reason=='release':e.drink_input(False,1.5)
            if reason=='audio':sound(e,'plr_drink_health_stop',1.5)
            self.assertIsNone(e.interaction,reason)
    def test_water_observation(self):
        r=Runtime(queue.Queue())
        r.file=io.StringIO()
        r.armed_at=0
        r.put(dict(type='canteen_shadow',name='update_canteen',raw_slots=[dict(value=0)]))
        r.drain()
        self.assertIn('water_observation',r.file.getvalue())
        self.assertIsNone(r.engine.interaction)
        self.assertNotEqual(r.engine.water,0)

if __name__=='__main__':unittest.main()
