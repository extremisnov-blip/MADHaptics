"""Compare complete mixed output against a matched drive at 100 Hz."""
import unittest
from BoostTelemetry_Checks import driver,event
from Integration_Checks import frame,play,D

def run_drive(boost=False,jump=False,channels=4,period=110,release=False):
    e=driver()
    e.hardware_channels=channels
    v=e.drive
    samples={}
    for i in range(761):
        t=1+i/100
        air=jump and 400<=i<455
        if i%10==0:play(e,D,t)
        v.input=(0,0 if release and i>=430 else 255,t)
        for n,x in [('rpm',.85),('gear',min(4,1+i//period)),('speed',min(44,9+i*.04)),
                    ('contact_candidate',int(not air)),('health',.8 if jump and i>=450 else 1)]:
            v.update(dict(type='state',name=n,value=x,context='a'),t)
        if i==400 and boost:event(e,t)
        if i==450 and jump:v.update(dict(type='vehicle_telemetry',id=2,eligible=True),t)
        samples[i]=frame(e,t)
    return samples

class Recovery(unittest.TestCase):
    def test_fourth_gear(self):
        base=run_drive()
        self.assertGreater(base[550][1],40)
        for boost,jump in [(True,False),(False,True),(True,True)]:
            got=run_drive(boost,jump)
            if jump:
                self.assertEqual(got[430][:2],(0,0))
                self.assertEqual(got[490],(100,)*4)
            else:self.assertEqual(got[550],base[550])
            self.assertEqual(got[650],base[650])
    def test_shift_during_boost(self):
        base=run_drive(period=180)
        got=run_drive(True,period=180)
        self.assertEqual(got[550],base[550])
        self.assertEqual(got[690],base[690])
    def test_two_channel_impact(self):
        got=run_drive(True,True,2)
        self.assertEqual(got[490],(0,0,100,100))
        self.assertTrue(all(x[:2]==(0,0) for x in got.values()))
    def test_release(self):
        got=run_drive(True,True,release=True)
        self.assertLess(max(got[690][:2]),10)
