import unittest
from unittest.mock import Mock
import FinalTest,compact_ui,settings_panel as prefs
from Update251_Checks import driving

class DevMix(unittest.TestCase):
    def test_saved_default(self):
        self.assertEqual(prefs.BASE['trigger_strength'],'dev_mix')
        d=prefs.public(dict(prefs.BASE,trigger_strength='default'))
        self.assertEqual(prefs.read_profile(d)['trigger_strength'],'default')
    def test_peaks(self):
        for g in range(2,6):
            for rate in (0,6):
                x=driving()
                x.car.dev_mix=x.tx.dev_mix=x.tx.strong_rpm=True
                kick=x.up(g,255,rate)
                peak=x.peak(g,1.32)
                for channel in (0,1):
                    self.assertEqual(kick[channel][1],84 if g==5 else 68)
                    self.assertEqual(peak[channel][1],63 if g==5 else 51)
    def test_top(self):
        for body in (True,False):
            x=driving()
            x.car.dev_mix=x.car.top_pressure=True
            x.car.drive_cruise=False
            x.car.drive_turbulence=body
            x.tx.effective_gear=x.road.high=5
            x.tx.stage='baseline'
            x.car.readings=lambda k,t:[.4] if k=='rpm' else []
            x.road.cap=20
            def at(t):return x.road.mix(t,x.car,(0,0,0,0),20,True,False,(0,220))
            for i in range(451):out=at(i/100)
            self.assertEqual((out[1],at(4.525)[1]),(12,16))
    def test_hover(self):
        self.assertEqual(tuple(compact_ui.STRENGTH_TIPS),prefs.VALUES['trigger_strength'])
        box=Mock()
        box.register.return_value="callback"
        tips=compact_ui.StrengthTips(box,prefs.VALUES['trigger_strength'])
        tips.hover(1)
        tips.hover(1)
        box.after.assert_called_once_with(2000,tips.show)
        tips.hover(2)
        box.after_cancel.assert_called_once()
        tips.clear()
        self.assertIsNone(tips.timer)
    def test_clean_launch(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import patch
        with TemporaryDirectory() as d, patch.object(prefs,'PATH',Path(d)/'prefs.json'), patch.object(prefs,'LEGACY',Path(d)/'old.json'):
            data=prefs.load()
            self.assertEqual(prefs.LABELS['trigger_strength'][prefs.VALUES['trigger_strength'].index(data['trigger_strength'])],"Dev's Mix")
            prefs.save(dict(data,trigger_strength='default'))
            self.assertEqual(prefs.load()['trigger_strength'],'default')

    def vehicle(self,mix):
        from MadMax_HapticArbiter_Capture import Vehicle
        v=Vehicle(speed_feedback=True)
        v.new_driving=v.live_mode=v.calculated=True
        v.dev_mix=mix
        v.drive_strength='recommended'
        v.mode(True)
        return v

    def test_boost_mix(self):
        for mix in (True,False):
            v=self.vehicle(mix)
            v._motor=lambda t:(6,10,23,45)
            v.drive_texture.boost(0,confirmed=True)
            level=64 if mix else 32
            for t,target in [(0,(level,level)),(.79,(level,level)),(1.25,(15,18) if mix else (10,13)),(1.41,(6,10))]:
                v.input=(0,255,t)
                self.assertEqual(v.motor(t),(*target,23,45))

    def test_burnout_mix(self):
        a,b=self.vehicle(False),self.vehicle(True)
        def feed(v,t):
            for n,x in [('gear',1),('rpm',.7),('contact_candidate',1)]:
                v.update(dict(type='state',name=n,value=x,context='car'),t)
            v.update(dict(type='motion_speed_candidate',context='car',value=0),t)
            v.update(dict(type='input',lt=255,rt=255),t)
            return v.motor(t)
        seen=set()
        for i in range(310):
            old,new=feed(a,i*.01),feed(b,i*.01)
            if a.rev_active is not None:
                self.assertEqual(new,tuple(min(100,x*2) for x in old[:2])+old[2:])
                seen.add(new[0])
        self.assertIn(100,seen)
        self.assertIn(70,seen)
