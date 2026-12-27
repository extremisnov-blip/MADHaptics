import unittest,json
from pathlib import Path
from types import SimpleNamespace
from Integration_Checks import engine,play,frame,D
from Impact_Checks import drive
from experimental_output import needs_wire,Driving,trigger,sony_report,WIRE_NOTICE,pulse
from settings_panel import BASE,public,read_profile

WI='animations/characters/mmax/world_interaction/sk012_mmax_fby_wi_'
L=WI+'ladder_'
T='animations/characters/mmax/combat/sk012_mmax_fby_ca_attack_thunderstick_heavy_stab_lf_'
Z=(0,0,0,0)
class Traversal(unittest.TestCase):
    def test_entry(self):
        e=engine()
        e.actions.camera=.92
        play(e,L+'enter_bottom_still_lf.ban')
        self.assertEqual(frame(e,1.01),(0,0,12,9))
        play(e,L+'enter_bottom_lf_cont.ban',1.35)
        self.assertEqual(frame(e,1.36),Z)
        play(e,L+'exit_top_lf.ban',2)
        self.assertEqual(frame(e,2.01),Z)
    def test_independent(self):
        e=engine(ladders=False)
        for s in ['enter_top_down_lf','slide_down']:
            play(e,L+s+'.ban')
            self.assertEqual(frame(e,1.01),Z)
    def test_slide(self):
        e=engine(zipline='off')
        e.actions.audio(e,'plr_slide_down_ladder',.8)
        for i in range(61):
            play(e,L+'slide_down.ban',1+i*.1)
        self.assertEqual(frame(e,7),e.interaction_values('zipline',6))
        play(e,L+'stop_slide_down_rf.ban',7.01)
        self.assertEqual(frame(e,7.02),e.interaction_values('zipline',6.02))
        play(e,L+'exit_slide.ban',7.03)
        self.assertEqual(frame(e,7.04),Z)
    def test_slide_phases(self):
        for foot in ('lf','rf'):
            e=engine()
            e.actions.audio(e,'plr_slide_down_ladder',.8)
            for i,phase in enumerate(('start_slide_down_'+foot,'slide_down','stop_slide_down_'+foot)):
                play(e,L+phase+'_weapon.ban',1+i*.12,clock=.9,duration=1.)
                self.assertEqual(frame(e,1.01+i*.12),e.interaction_values('zipline',.01+i*.12))
                self.assertEqual(e.actions.slide,1)
            play(e,L+'idle_lf.ban',1.4)
            self.assertEqual(frame(e,1.41),Z)
    def test_top_exit(self):
        for suffix in ('','_weapon','_jerrycan'):
            e=engine()
            e.actions.audio(e,'plr_ladder_footsteps',.8)
            clip=L+'exit_top_lf'+suffix+'.ban'
            play(e,clip,1,.49)
            self.assertEqual(frame(e,1),Z)
            play(e,clip,1.02,.50)
            self.assertEqual(frame(e,1.03),(0,0,12,9))
            play(e,clip,1.15,.61)
            self.assertGreater(frame(e,1.21)[2],0)
            self.assertEqual(frame(e,1.28),Z)
            off=engine(ladders=False)
            play(off,clip,1,.50)
            self.assertEqual(frame(off,1.01),Z)
    def test_slide_loss(self):
        e=engine()
        e.hardware_channels=2
        e.actions.audio(e,'plr_slide_down_ladder',.8)
        play(e,L+'slide_down.ban')
        self.assertEqual(frame(e,1.01),(0,0,5,5))
        self.assertEqual(frame(e,1.25),Z)
    def test_platform(self):
        e=engine()
        for i in range(6):
            play(e,WI+'platform_enter_bottom_lf.ban',1+i*.1,.1*i)
            v=frame(e,1+i*.1)
        self.assertEqual(frame(e,1.55)[2:],(9,7))
        self.assertEqual(frame(e,1.60)[2:],(7,6))
        e.platform.cancel(e,1.61)
        self.assertEqual(frame(e,1.62),Z)
    def test_kick(self):
        e=engine()
        play(e,T+'start.ban')
        self.assertEqual(frame(e,1.01),(90,)*4)
        self.assertEqual(frame(e,1.09),(84,)*4)
        e.native(15000,0,2.31)
        self.assertEqual(frame(e,2.32),(70,)*4)
        e.native(0,0,2.33)
        e.native(15000,0,2.45)
        self.assertLess(frame(e,2.46)[0],70)
        self.assertIsNone(e.actions.combat(2.90))
    def test_stab_filters(self):
        for s in ['start_miss','wall_recoil','into','end']:
            e=engine()
            play(e,T+s+'.ban')
            self.assertIsNone(e.actions.combat(1.01))
        e=engine(thunder_execution=False)
        play(e,T+'start.ban')
        self.assertIsNone(e.actions.combat(1.01))
    def test_timeout(self):
        e=engine()
        play(e,T+'start.ban')
        e.native(5000,0,1.05)
        self.assertEqual(e.actions.combat(1.5),Z)
        e.native(0,0,1.55)
        e.native(5000,0,3.3)
        self.assertIsNone(e.actions.combat(3.31))
    def test_translation(self):
        e=engine()
        e.hardware_channels=2
        play(e,T+'start.ban')
        self.assertEqual(frame(e,1.01),(0,0,90,90))
        e.native(20000,0,2.30)
        self.assertEqual(frame(e,2.31),(0,0,70,70))
    def test_impact(self):
        for channels in (2,4):
            e=engine(**BASE)
            e.hardware_channels=channels
            play(e,D)
            e.drive.pulses['ram']=(1,e.drive.ram_sequence(1))
            self.assertEqual(sum(x[0] for x in e.drive.pulses['ram'][1]),1200)
            self.assertEqual(frame(e,1.06),(40,40,100,100) if channels==4 else (0,0,100,100))
    def test_strong(self):
        e=engine(strong_ramming=True)
        e.drive.mode(True)
        self.assertEqual(sum(x[0] for x in e.drive.ram_sequence(1)),1800)
    def test_usb(self):
        for bus in (1,2):
            h=SimpleNamespace(enumerate=lambda *args:[dict(product_id=0x0df2,bus_type=bus,usage_page=1,usage=5,path=b'edge')])
            self.assertEqual(needs_wire('sense',h),bus!=1)
            self.assertFalse(needs_wire('ds4',h))
        self.assertTrue(needs_wire('sense',SimpleNamespace(enumerate=lambda *args:[])))
    def test_experimental(self):
        e=engine(**BASE)
        play(e,D)
        e.drive=drive(32)
        e.drive.strong_ramming=False
        e.drive.ram(1)
        e.envelope=1
        e.focused=False
        v=(40,40,80,80)
        self.assertEqual(Driving(BASE).frame(e,1.05,v),(trigger(40),)*2)
        self.assertEqual(sony_report('sense',(50,50,0,0))[11:22],trigger(50))
        self.assertEqual(sony_report('ds4',(0,0,70,70))[4:6],bytes([178,178]))
        self.assertNotEqual(pulse(0,50),pulse(1,50))
    def test_settings(self):
        vals=dict(BASE,ladders=False,thunder_execution=False,strong_ramming=True)
        new=read_profile(public(vals))
        for key in ['ladders','thunder_execution','strong_ramming']:self.assertEqual(new[key],vals[key])
        for p in Path('locales').glob('*.json'):
            for k in ['Ladder Vibrations','Stronger Ramming Effect','Thunderstick executions',WIRE_NOTICE]:
                self.assertTrue(json.loads(p.read_text())['strings'][k])
