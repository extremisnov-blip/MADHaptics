import json,unittest,struct,tempfile,queue
from pathlib import Path
from unittest.mock import MagicMock,patch
import FinalTest
import settings_panel as prefs
import experimental_output as hw
from calculated_drive import LiveRoad
from support25 import inspect_game
import skins
from integration import Engine
from Experimental_Checks import engine,opts
import strikes

class Version25(unittest.TestCase):
    def make(self,feel='intended2',strength='default'):
        e=Engine(lambda *args,**kw:None)
        e.configure(prefs.select(dict(prefs.BASE,trigger_strength=strength),feel))
        return e
    def test_public(self):
        self.assertEqual(prefs.feel(prefs.BASE),'intended2')
        self.assertEqual(prefs.BASE['drive_cruise'],'off')
        for feel in prefs.FEELS:
            for strength in prefs.VALUES['trigger_strength']:
                d=prefs.select(dict(prefs.BASE,trigger_strength=strength),feel)
                j=prefs.public(d)
                self.assertEqual(j['driving_feel'],feel)
                self.assertFalse({'road','drive_strength','drive_strong_climb'} & j.keys())
                self.assertEqual(prefs.read_profile(j),d)
    def test_legacy_import(self):
        self.assertEqual(prefs.feel(prefs.read_profile(dict(road='refined',counter='full'))),'legacy')
        for key,feel in [('calculated','intended2'),('recommended','intended')]:
            self.assertEqual(prefs.feel(prefs.read_profile(dict(prefs.BASE,drive_strength=key))),feel)
    def test_band(self):
        m=LiveRoad()
        m.high=5
        m.cap=35
        for i in range(1,91):
            l=m.wind_level(i*.1,.1,5,30,200,True,False,True)
            if i==30:self.assertEqual((l,m.wind_right),(10,2))
            if i==60:self.assertEqual(m.wind_right,2)
            if i>=80:self.assertEqual((l,m.wind_right),(15,5))
        for i in range(1,12):l=m.wind_level(9+i*.1,.1,5,28,180,True,False,True)
        self.assertEqual((l,m.wind_right),(0,0))
    def test_doors(self):
        e=self.make()
        e.experiment['door']=dict(until=10,closed=False,last_hit=-1e9)
        for t,n,expected in [(1,'open',70),(1.03,'open',70),(1.8,'open',85),(2.5,'open_crash',100)]:
            e.audio(dict(name='doors_kick_'+n,identity_route='event_getInfo',result=0),t)
            self.assertEqual(e.sample(t)[0],(expected,)*4)
        self.assertTrue(e.experiment['door']['closed'])
        self.assertEqual(strikes.strike(3,1.25),1)
    def test_headers(self):
        w=MagicMock()
        app=MagicMock(root=w)
        c=MagicMock()
        c.winfo_width.return_value=660
        c.__getitem__.return_value=36
        def check(name):
            self.assertTrue((Path(skins.__file__).parent/'art'/(name+'.png')).exists(),name)
            return MagicMock()
        with patch.object(skins.tk,'Canvas',return_value=c),patch.object(skins,'art',side_effect=check) as art:
            skins.title(app,w,'MADHaptics    /    Arbiter 2.5',lambda:None,True)
            for name in skins.NAMES:
                app.skin.get.return_value=name
                c.redraw()
            art.assert_any_call('MADHAPTICS')
            self.assertGreaterEqual(c.create_text.call_count,4)
    def test_pe_report(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'fake'
            f.write_bytes(b'bad')
            with self.assertRaises(ValueError):inspect_game(f)
            image=bytearray(512)
            image[:2]=b'MZ'
            struct.pack_into('<I',image,60,128)
            image[128:132]=b'PE\0\0'
            struct.pack_into('<I',image,208,98074624)
            f.write_bytes(image)
            self.assertTrue(inspect_game(f)['size_match'])
    def test_scale(self):
        for feel in prefs.FEELS:
            for key,factor in zip(prefs.VALUES['trigger_strength'],(.5,.75,1,1.5,2)):
                e=self.make(feel,key)
                e._position('driver',1,'telemetry')
                e.envelope=1
                e.drive.motor=lambda t:(20,40,7,11)
                out,_=e.mix(2,(0,0,0,0),False)
                self.assertEqual(out,(20,40,7,11) if feel=='legacy' else (20*factor,40*factor,7,11))
    def test_steam_and_adapt(self):
        e=self.make()
        e.hardware_channels=2
        e.interaction25=True
        self.assertEqual(e.project((70,70,70,70),'movement'),(0,0,70,70))
        self.assertEqual(e.project((0,5,0,0),'movement'),(0,0,0,5))
        self.assertEqual(e.project((0,10,10,5),'road'),(0,0,10,6))
        with patch.object(hw,'USB') as usb:
            xi=MagicMock()
            usb.return_value.dev.send_feature_report.side_effect=len
            pads=hw.Pads(xi)
            pads.write((4,12,10,5))
            xi.write.assert_called_once_with((0,0,10,5))
            self.assertEqual(usb.return_value.dev.send_feature_report.call_count,2)
    def test_dualsense(self):
        e=engine()
        e.drive.live_mode=True
        e.drive.trigger_gain=1
        d=hw.Driving(opts(adaptive=True,translate=True))
        e.road_triggers=(0,1)
        low=d.frame(e,1,(0,1,0,0))
        e.road_triggers=(0,25)
        high=d.frame(e,1.04,(0,25,0,0))
        self.assertNotEqual(low[1],high[1])
