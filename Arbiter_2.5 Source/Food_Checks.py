import unittest,queue
from FinalTest import Runtime
from calculated import Lab
from food25 import CLIPS,ZERO
from settings_panel import BASE
class FoodTests(unittest.TestCase):
    def test_clock(self):
        for k,n in CLIPS.items():
            l=Lab()
            c=[0,3.52,2.769,5.4][n]
            l.observe(dict(type='animation_playback',clip_paths=['animations/characters/mmax/world_interaction/'+k+'.ban'],clock_s=c),10,10)
            self.assertTrue(any(l.effects(10)))
            if n==3:self.assertTrue(any(any(l.effects(10+i*.01)) for i in range(30,65)))
            self.assertEqual(l.effects(12),ZERO)
    def test_interrupt(self):
        l=Lab()
        l.food.pose(next(iter(CLIPS)),3.55,1)
        self.assertEqual(l.effects(1,True),ZERO)
        self.assertEqual(l.effects(1.01),ZERO)
    def test_board(self):
        e=Runtime(queue.Queue()).engine
        e.configure(dict(BASE,drive_strength='calculated'))
        e.event(dict(type='graph_output',name='act_hit_by_spear',details={}),1)
        self.assertNotIn('board_hit',e.last)
        e.event(dict(type='boarding_action',name='act_hit_by_spear',details={'player_match':True}),2)
        self.assertEqual(e.last['board_hit'],2)
        e.drive.update(dict(type='mode',driving=True),2)
        e.drive.motor=lambda t:(70,70,0,0)
        e.legacy.custom_levels=lambda v:v
        for t in [2.05,2.26,2.31]:
            e.mix(t,ZERO,False)
            if t==2.05:self.assertEqual(e.road_triggers,(0,0))
            elif t==2.26:self.assertTrue(0<e.road_triggers[0]<70)
            else:self.assertEqual(e.road_triggers[0],70)
