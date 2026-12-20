import unittest
from new_driving import Pedal,DriveTexture
from calculated_drive import LiveRoad
from types import SimpleNamespace

class CruiseRC6(unittest.TestCase):
    def test_curve(self):
        for i,v in enumerate((0,0,.05,.1,.18,.3,.45,.6,.78,.92,1)):
            self.assertAlmostEqual(Pedal.gain(i*25.5),v)

    def test_interval(self):
        p=Pedal()
        for i in range(90):
            p.observe(i*.1,1 if i<5 else 2 if i<20 else 3 if i<80 else 4,255,i in (5,20,80))
            self.assertAlmostEqual(p.scale,1 if i<80 else .6)
        p.observe(9,3,255,True)
        self.assertEqual(p.scale,1)

    def drive(self,calc,gas=128,cruise=True):
        tx=DriveTexture()
        tx.live_mode=True
        tx.calculated=calc
        road=LiveRoad()
        car=SimpleNamespace(drive_texture=tx,calculated=calc,drive_turbulence=False,
            drive_strong_climb=True,drive_cruise=cruise,rev_active=None,readings=lambda *args:[])
        def tick(i,rt=gas):
            t=i*.01
            g=3 if i<50 else 4
            shifting=50<=i<82
            base=tx.sample(t,g,(0,rt),20,True,shifting,strength='recommended')
            return road.mix(t,car,base,20,True,shifting,(0,rt))
        return road,tx,tick

    def test_preset_separation(self):
        for rt in (60,102,128,153,255):
            pair=[]
            for calc in (False,True):
                road,tx,tick=self.drive(calc,rt)
                for i in range(83):out=tick(i)
                pair.append(out)
            self.assertEqual(pair[0][:2],(34,34))
            expected=round(34*Pedal.gain(rt))
            self.assertEqual(pair[1][:2],(expected,expected))
            self.assertEqual(pair[0][2:],pair[1][2:])

    def test_cruise_releases_before_speed_changes(self):
        for calc in (False,True):
            road,tx,tick=self.drive(calc)
            for i in range(1000):tick(i)
            if calc:self.assertTrue(.15<road.cruise<.40)
            else:self.assertEqual(road.cruise,1)
            tick(1000,180)
            self.assertEqual(road.cruise,0 if calc else 1)
            for i in range(1001,1300):tick(i,180)
            if calc:self.assertTrue(.15<road.cruise<.40)
            else:self.assertEqual(road.cruise,1)
            tick(1300,60)
            self.assertEqual(tick(1301,255)[1],tx.feather_level)
            self.assertEqual(tx.feather_level,38)

    def test_cruise_off(self):
        road,tx,tick=self.drive(True,128,False)
        for i in range(1000):tick(i)
        self.assertEqual(road.cruise,0)
