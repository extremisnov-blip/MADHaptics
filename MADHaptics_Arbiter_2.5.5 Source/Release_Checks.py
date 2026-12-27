"""Arbiter offline checks. The UI harness does not open a display or connect to a game."""
import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch,MagicMock
from contextlib import ExitStack
from Integration_Checks import engine,frame,ZERO,sound,D,play
import FinalTest as app
import settings_panel as panel

class Release(unittest.TestCase):
    def test_protection(self):
        for name in ('Grand · limb bone-break final','Grand · execution/counter closing','Shotgun execution · closing animation'):
            e=engine()
            e.effect(1,name,.25,lambda a:(4,8,9,12),100,delay=.25)
            e.native(65535,65535,1.01)
            sound(e,'vehicle_explodes',1.02)
            self.assertEqual(frame(e,1.03),ZERO)
            e.native(65535,65535,1.32)
            sound(e,'vehicle_explodes',1.33)
            self.assertEqual(frame(e,1.34),(4,8,9,12))
            e.native(49000,49000,1.51)
            self.assertEqual(frame(e,1.52),ZERO)
            e.native(0,0,1.54)
            e.native(65535,0,1.56)
            self.assertEqual(frame(e,1.57),(0,0,100,0))
    def test_interrupt_blast(self):
        e=engine()
        e.native(65535,0,1)
        sound(e,'vehicle_explodes',1.01)
        self.assertEqual(frame(e,1.02)[2],100)
        e.effect(1.03,'Grand · shiv accent',.06,lambda a:ZERO,90)
        self.assertEqual(frame(e,1.05),ZERO)
        self.assertEqual(frame(e,1.10),ZERO)
    def test_fade_duration(self):
        e=engine()
        play(e,D)
        e.drive.motor=lambda t:(0,80,0,0)
        e.mix(1,ZERO,False)
        e.focus_until=1.205
        levels=[e.mix(1+.01*i,ZERO,False)[0][1] for i in range(1,31)]
        self.assertEqual([levels[i] for i in (9,19,24,29)],[40,0,40,80])
    def test_climb_profile(self):
        e=engine()
        p=e.platform
        p.grip(e,1)
        self.assertEqual([p.pressure(t) for t in (1,1.15,1.30,1.80)],[1,3,5,0])
        self.assertEqual(e.sample(1.16)[0][2:],(0,12))
        p.finish(e,1.84)
        self.assertEqual(e.sample(2.01)[0][2:],(0,8))
    def test_presets(self):
        self.assertEqual(panel.read_profile({'native_intensity':'mad_max_iv'})['native_intensity'],'default')
        with self.assertRaises(ValueError):panel.read_profile({'evade':'bogus'})
        for k,choices in panel.VALUES.items():
            if k in ('impulses','vehicle_intensity','custom_intensity','telegraph_intensity'):continue
            if k=='native_intensity':choices=panel.SIMPLE
            if k=='redirect':choices=('on',)
            for value in choices:
                self.assertEqual(panel.read_profile(dict(panel.BASE,**{k:value}))[k],value)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'preset.json'
            values=dict(panel.BASE,output='mix',counter='75%',combat_triggers='off',diagnostics=True,shotgun='native',sniper='off')
            panel.save(values,path)
            self.assertEqual(panel.read_profile(json.loads(path.read_text())),dict(values,output="adapt"))
    def test_removed_settings(self):
        old=dict(panel.BASE,telegraph_intensity='medium',vehicle_intensity='off',native_intensity='very_high_iv',sounds=True)
        self.assertEqual(panel.read_profile(old),dict(panel.BASE,telegraph_intensity='medium'))
    def test_launcher_logic(self):
        class Value:
            def __init__(self,*a,**kw):self.v=kw.get('value')
            def set(self,v):self.v=v
            def get(self):return self.v
        class Widget(MagicMock):
            def current(self,i=None):
                if i is not None:self.i=i
                return self.i
        with ExitStack() as stack:
            path=Path(stack.enter_context(tempfile.TemporaryDirectory()))/'prefs.json'
            stack.enter_context(patch.object(panel,'PATH',path))
            for mod,keys in [(app.ttk,'Style Combobox Button'),(app.tk,'PhotoImage Button Menubutton Label Frame Checkbutton Menu Canvas Toplevel LabelFrame')]:
                for k in keys.split():stack.enter_context(patch.object(mod,k,lambda *a,**kw:Widget()))
            for k in ('BooleanVar','StringVar'):stack.enter_context(patch.object(app.tk,k,Value))
            stack.enter_context(patch.object(app.Runtime,'start'))
            stack.enter_context(patch('desktop.restyle'))
            stack.enter_context(patch('desktop.draw_title'))
            ui=app.App(Widget(),app.Runtime)
            self.assertEqual(ui.values(),panel.BASE)
            self.assertFalse({'native','redirect'} & ui.controls.keys())
            ui.controls['trigger_strength'].current(3)
            ui.vars['vehicle_triggers'].set(False)
            ui.changed('vehicle_triggers')
            self.assertIn('trigger_strength',ui.reasons)
            ui.vars['vehicle_triggers'].set(True)
            ui.changed('vehicle_triggers')
            self.assertNotIn('trigger_strength',ui.reasons)
            self.assertEqual(ui.values()['trigger_strength'],'high')
            ui.controls['trigger_strength'].current(2)
            self.assertFalse(ui.show_terminal.get())
            self.assertIsNone(ui.console.window)
            for skin in ('Windows XP','Windows 98','Glossy','Wasteland'):
                ui.skin.set(skin)
                ui.change_skin()
                panel.save(ui.values())
                self.assertEqual(panel.load()['skin'],skin)
            ui.vars['combat_triggers'].set(False)
            ui.changed('combat_triggers')
            self.assertEqual(ui.values()['counter'],'off')
            ui.controls['counter'].current(2);ui.changed('counter')
            self.assertEqual(ui.values()['counter'],'50%')
            self.assertFalse(hasattr(ui,'open_legacy'))
            self.assertTrue({'backend','fifth_gear_intensity','combat_intensity'}<=ui.controls.keys())
            self.assertFalse({'sounds','vehicle_intensity','custom_intensity','native_intensity'}&ui.controls.keys())
            self.assertEqual(ui.controls['telegraph_intensity'].current(),0)
            self.assertEqual(ui.values()['fifth_gear_intensity'],'conservative')
            ui.start()
            self.assertEqual(ui.worker.engine.cfg['combat_triggers'],'off')
            self.assertEqual(panel.load(),ui.values())
            self.assertFalse(ui.worker.diagnostics)
            ui.q.put(('controller',('XInput',2,'adapt')))
            ui.poll()
            self.assertTrue(ui.vars['adapt'].get())
            self.assertEqual(ui.values()['output'],'normal')
    def test_projection(self):
        e=engine()
        e.hardware_channels=2
        self.assertEqual(e.project((80,90,12,5),'combat'),(0,0,12,5))
        self.assertEqual(e.project((80,90,12,5),'road'),(0,0,26,39))
        self.assertEqual(e.project((80,90,0,0),'movement'),(0,0,80,90))
        e.configure(dict(output='mix'))
        self.assertEqual(e.project((50,50,50,50),'combat'),(0,0,50,50))
    def test_counter(self):
        for value,level,ms in [('full',50,400),('75%',38,300),('50%',25,200),('off',0,0)]:
            e=engine(counter=value,combat_triggers='off')
            e.event(dict(type='game_event',name='ply.counter.ready'),1)
            self.assertEqual(frame(e,1.01)[0],level)
            self.assertEqual(frame(e,1.01+ms/1000)[0],0)
    def test_two_motor_combat(self):
        for level in (50,100):
            e=engine(output='adapt')
            e.effect(1,'Normal counter confirmation',.4,lambda age:(level,level,0,0),101)
            self.assertEqual(frame(e,1.05),(0,0,0,level))
        e=engine(output='adapt')
        e.grand=dict(closed=False,family='limb',start=1,cue=3,armed_at=1,path='')
        e.effect(1,'Grand · opening jolt',3,lambda a:(0,0,0,55),96)
        self.assertEqual(e.mix(3.1,(50,50,0,55),True)[0],(0,0,55,32))
        e.grand['closed']=True
        self.assertEqual(e.mix(3.11,(50,50,0,55),True)[0],(0,0,0,55))
    def test_adrenaline_overlay(self):
        e=engine()
        e.native(65535,0,1)
        e.adrenaline_start(1,42,'fall')
        self.assertEqual(frame(e,1),(0,0,100,42))
        self.assertTrue(e.native_eligible)
        for t in (1.1,1.7):
            e.observe_adrenaline(dict(clip_paths=['a/mmax/general/sk012_mmax_fby_gn_getup_faceup_combat.ban'],clock_s=t,duration_s=2),t)
        self.assertTrue(e.adrenaline.down)
    def test_capture_disabled(self):
        from session import Session
        s=Session(None)
        s.note('ready')
        s._timeline({'type':'signal'})
        self.assertIsNone(s.finish({}))
    def test_weapon_preferences(self):
        for name,key in [('Sniper game-event feedback','sniper'),('Shotgun shot','shotgun')]:
            for mode in ('native','off'):
                e=engine(**{key:mode})
                e.pulse(1,name,(100,)*4)
                e.native(65535,0,1.02)
                self.assertEqual(frame(e,1.03),(0,0,100,0) if mode=='native' else ZERO)
    def test_interactions_off(self):
        e=engine(drink='off',fuel='off',refill='off',flash='off',jump='off')
        for fam in ('drink','water_tap','water_low','fuel'):
            e.interaction_phase(fam,'start',1,2)
            self.assertIsNone(e.interaction)
        e.effect(1,'Flashlight click',.30,lambda a:(0,0,3,0),45)
        e.jump_pulse(1,'Audio jump',True)
        self.assertEqual(frame(e,1.05),ZERO)
    def test_route_full_frame(self):
        e=engine(output='adapt')
        play(e,D)
        e.drive.motor=lambda t:(0,80,5,0)
        self.assertEqual(e.mix(1,ZERO,False)[0],(0,0,5,34))
        e=engine(output='adapt')
        e.effect(1,'Grand · test',1,lambda a:(100,100,13,24),100)
        self.assertEqual(frame(e,1.1),(0,0,13,24))
        e=engine(output='mix')
        e.effect(1,'Grand · test',1,lambda a:(50,50,50,50),100)
        self.assertEqual(frame(e,1.1),(0,0,50,50))

class PackagingAndDrag(unittest.TestCase):
    def test_frozen_import(self):
        import subprocess,sys,shutil
        root=Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder)
            for src in [root,root/'MaxObserver',root/'ArbiterRuntime']:
                for f in src.glob('*.py'):shutil.copy(f,d)
            shutil.copytree(root/'MaxObserver',d/'MaxObserver',ignore=shutil.ignore_patterns('*.py','__pycache__'))
            shutil.copy(root/'MaxObserver'/'blast_cues.py',d/'MaxObserver')
            shutil.copy(root/'MaxObserver'/'audio_forward.py',d/'MaxObserver')
            subprocess.run([sys.executable,'-c',"import sys,os;sys._MEIPASS=os.getcwd();import FinalTest,catalog,movement_trace;assert movement_trace.CANDIDATES and (catalog.HERE/'build.json').exists()"],cwd=d,check=True)
    def test_drag(self):
        from types import SimpleNamespace as NS
        import skins
        canvas=MagicMock()
        canvas.winfo_width.return_value=600
        win=MagicMock()
        win.winfo_x.return_value=100
        win.winfo_y.return_value=50
        with patch.object(skins.tk,'Canvas',return_value=canvas):
            skins.title(MagicMock(),win,'Test',MagicMock())
        handlers={call.args[0]:call.args[1] for call in canvas.bind.call_args_list}
        self.assertNotIn('<ButtonPress-1>',handlers)
        self.assertNotIn('<B1-Motion>',handlers)
        win.geometry.assert_not_called()
    def test_skin_assets(self):
        import struct
        for key in 'base options header MADHAPTICS ARBITER_TERMINAL LEGACY_OPTIONS LEGACY_SETTINGS CONTROLLER DRIVING ON_FOOT IMPULSE_HAPTICS WEAPON_FEEDBACK PROGRAM'.split():
            data=(Path(__file__).parent/'art'/(key+'.png')).read_bytes()
            self.assertEqual(data[:4],b'\x89PNG')
            self.assertGreater(min(struct.unpack('>II',data[16:24])),0)
