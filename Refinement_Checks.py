import unittest
from Trial_Checks import new
from Combat_Checks import pick,play,game,sound,frame,move,advance

class Refinements(unittest.TestCase):
    def test_zipline(self):
        e=new()
        e.cfg={'strong_zipline':'on'}
        for age,v in [(0,10),(1.75,20),(3.5,30),(5.25,40),(7,50),(11,50)]:
            self.assertEqual(e.interaction_values('zipline',age),(v,v,0,0))
    def stomp(self):
        e=new()
        advance(e,pick('special_critical_floored_stomp'),.6)
        game(e,'ply.camera.shake.medium',1.6)
        return e
    def test_lizard(self):
        e=self.stomp()
        sound(e,'snd_lizard_stomp01',1.652)
        self.assertEqual(frame(e,1.68),(0,0,24,24))
    def test_stomp(self):
        e=self.stomp()
        self.assertEqual(frame(e,1.674),(0,0,0,0))
        self.assertEqual(frame(e,1.676),(80,)*4)
    def test_direct(self):
        e=self.stomp()
        move(e,25,1.61)
        self.assertEqual(frame(e,1.62),(80,)*4)
        frame(e,1.70)
        self.assertEqual(e.grand['hits'],1)
    def test_throw(self):
        for age,can,ok in [(.2,False,True),(.8,False,False),(.2,True,False)]:
            e=new()
            play(e,'animations/characters/mmax/combat/sk012_mmax_fbp_cu_attack_throw_thunderstick_aim_timeblend_combat_into.ban')
            if can:sound(e,'plr_nav_jerrycan',1.1)
            sound(e,'excl_ogc_max_thunderstick_throw_04',1+age)
            self.assertEqual(e.throw_at>0,ok)
