import unittest
from Integration_Checks import engine,ZERO
from settings_panel import read_profile,public,BASE

class Warnings(unittest.TestCase):
    def test_settings_and_levels(self):
        self.assertEqual(read_profile({'native_intensity':'low'})['telegraph_intensity'],'off')
        for choice,normal,red in [('off',0,0),('lowest',5,12),('medium',20,50),('high',40,100)]:
            saved=public(dict(BASE,telegraph_intensity=choice))
            self.assertEqual(read_profile(saved)['telegraph_intensity'],choice)
            e=engine(telegraph_intensity=choice)
            e.event(dict(type='parry_progress',details=dict(remaining=.85)),1)
            self.assertEqual(e.mix(1.06,ZERO,False)[0],(normal,normal,0,0))
            e.event(dict(type='unblockable_icon'),1.07)
            self.assertEqual(e.mix(1.08,ZERO,False)[0],(red,red,0,0))
            self.assertEqual(e.mix(1.2,ZERO,False)[0],ZERO)
    def test_claim_and_vehicle(self):
        e=engine(telegraph_intensity='high')
        e.event(dict(type='unblockable_icon'),1)
        self.assertEqual(e.mix(1.01,(15,17,37,40),True)[0],(15,17,37,40))
        e._position('driver',1.02,'telemetry')
        e.event(dict(type='unblockable_icon'),1.03)
        self.assertFalse(e.tele.telegraph.red_active(1.04))
    def test_native_preserved(self):
        e=engine(telegraph_intensity='medium')
        e.native(65535,0,1)
        e.event(dict(type='unblockable_icon'),1)
        self.assertEqual(e.mix(1.01,ZERO,False)[0],(50,50,100,0))
