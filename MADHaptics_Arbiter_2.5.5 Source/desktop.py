"""Single window Windows desktop front end."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
import os,sys,queue,json
import settings_panel as prefs
import languages as lang
from languages import tr
import asi_config,surprise,compact_ui

BG='#ece9d8'
BLUE='#003399'
ICON=Path(__file__).with_name('App.ico')
from launcher import Session
from support25 import about,troubleshoot
from availability import blocked
FEEL_HELP=("1.0.1's Design , for those that prefer it over the newest iterations",
           "Not recommended. This first draft of Intended , only retained for legacy reasons. It makes limited use of advanced driving telemetry and overall doesn't feel as good as Intended (final).",
           "Recommended. Advanced Driving telemetry gives driving a dynamic, organic feel. Try Different Impulse Strength levels that fit your comfort and try Adaptive Cruising settings to reduce viberation fatigue while driving.")
HELP={
'stronger_final_blows':"Blends the game's rumble into finishing hits. Earlier parts of the move stay protected.",
'boost_haptics':'Enable or disable custom vehicle boost feedback. Native game rumble and all other driving feedback remain unchanged.',
'strong_ramming':'Stronger Ramming Effect','ladders':'Ladder Vibrations','thunder_execution':'Thunderstick executions',
'topdog':'Top Dog executions (experimental)',
'strong_rpm':'At full throttle, an upshift starts the RPM climb with a 34% trigger kick (42% in fifth) at Default strength.',
'top_pressure':'Increases right trigger pressure after four seconds at sustained top speed.',
'driving_feel':'Choose Legacy, Intended 0.5 or the recommended Intended preset.',
'trigger_strength':"Dev's Mix uses Very High kicks, boost and burnout, High RPM peaks and High top-speed pressure. Other effects stay at Default. Legacy keeps its own levels.",
'food':'Play feedback for canned food, critters and maggots.',
'shotgun_reload':'Pulse both triggers on open and close and the left motor for each shell during on-foot reloads.',
'strangle':'Experimental. Rising trigger pressure during stealth strangling. Audio, native rumble or a timer can trigger the final impact. Requires a matching Max animation.',
'auto_scan':'Check for MadMax.exe every two seconds. Manual Stop pauses scanning until Start or re-enabling this option.',
'auto_tray':'Hide Arbiter five seconds after connecting. Click the countdown to keep this window open.',
'auto_close':'Exit after an active session disconnects, including game exit. Manual Stop keeps the window open.',
'native':'Keep original game feedback for events Arbiter does not cover. The stronger signal wins on each motor.',
'gain':'Original game rumble only. Low adds 25%, Medium 50%, High doubles it. MAD reaches full strength early.',
'pressure':'Legacy only: add right trigger pressure as fifth gear exceeds normal cruising speed.',
'drive_turbulence':'Adds subtle high-gear texture. At sustained top speed the left motor rises from 10% to 15% and the right to 5% over eight seconds.',
'drive_cruise':'Intended softens steady trigger feedback over a minute, remembers short bends and restores pressure under load. Intended 0.5 uses a simple fade.',
'telegraph_intensity':'Optional incoming attack warnings from HUD icons. Off by default. Icons can refresh repeatedly. For clearer warnings, switch off Combat Impulse Haptics.',
'counter':'A 400 ms cue when the game signals counter readiness. Medium uses 75% for 300 ms, Low 50% for 200 ms. Can be enabled independently.',
'combat_triggers':'Disable combat trigger effects and switch counters off. Choose a counter strength afterwards to keep those cues alone.',
'vehicle_triggers':'Feel RPM, braking and vehicle actions through the triggers.',
'zipline':'Zipline vibrations','strong_zipline':'Stronger zipline effect',
'movement_triggers':'Use the triggers for movement, climbing and interactions on foot.',
'adapt':'Experimental. Two motors use lighter driving feedback, mixed movement cues and split combat feedback. Right carries counters and pressure, left carries special cue jolts. Automatic on two-channel output.',
'redirect':'Route quieter game rumble to free triggers during side burner use. Requires vehicle triggers and four motors.',
'adrenaline':'Activates a heartbeat pattern on different kinds of impact. Full includes vehicle reactions. Special moves end the pulse.',
'drink':'Pulse with confirmed drinking so holding a button alone stays quiet.',
'fuel':'Feel the pouring rhythm when refueling.',
'refill':'Feel water entering the canteen at low sources and taps.',
'evade':'Enable or disable custom evade feedback. Directional evade timing follows animation progression.',
'jump':'Add a landing tap to ordinary jumps. Heavy fall heartbeat has its own setting.',
'flash':'Alternate the main motors for a small switch click.',
'climbing':'Mark hand contact, the pull and the final settle on a platform.',
'basic':'Confirm light and heavy contacts and cover missing weapon hit cues.',
'diagnostics':'Record detailed local logs, controller inputs and gameplay captures in Results for troubleshooting.',
'verbose':'Print the event readout in the black console only during diagnostics. Otherwise it shows basic status.',
'backend':'Automatic selects a controller route. SDL3 requires SDL3.dll beside the program.',
'fifth_gear_intensity':'Conservative is recommended. It keeps the first climb strong and settles repeated climbs to a quieter cruise.',
'combat_intensity':'Scale ordinary hit feedback. Stronger presets may mask differences between strikes.',
}
for k in ('sniper','shotgun'):HELP[k]='Lower the custom pulse, choose Native for game feedback alone, or try Off to suppress overlapping game rumble. Off can mute nearby effects.'
from skins import Console,title as draw_title,restyle,NAMES

class App:
    def __init__(self,root,worker_type):
        self.root=root;self.worker_type=worker_type;self.worker=None;self.q=queue.Queue(2048)
        self.launch=Session(self,ICON)
        self.skin=tk.StringVar(value='Wasteland')
        self.show_terminal=tk.BooleanVar(value=False)
        self.console=Console(self);self.console.say('Arbiter 2.5.5 | Waiting for MadMax.exe and controller')
        self.active=False;self.remember=None;self.forced=False;self.verbose=False;self.vars={};self.controls={}
        self.capturing='--capture' in sys.argv
        self.root.title('Arbiter Capture · Ready' if self.capturing else 'MADHaptics | Arbiter 2.5.5')
        root.configure(bg=BG);root.resizable(False,False)
        sw,sh=int(root.winfo_screenwidth()),int(root.winfo_screenheight())
        width,height=compact_ui.size(sw,sh)
        root.geometry(f'{width}x{height}')
        if os.name=='nt':root.iconbitmap(default=str(ICON))
        root.option_add('*Font',('Segoe UI',-12))
        root.option_add('*Background',BG)
        root.option_add('*Listbox.background','white')
        style=ttk.Style()
        style.theme_use('clam')
        style.configure('TCombobox',padding=2,background='#c1d6fc',arrowcolor='#163d78',bordercolor='#7f9db9')
        style.map('TCombobox',fieldbackground=[('readonly','white')],selectbackground=[('readonly','white')],selectforeground=[('readonly','black')])
        style.configure('TButton',padding=(8,4),background='#faf9f4',bordercolor='#3465a4',relief='raised')
        style.map('TButton',background=[('active','#fff1ca'),('pressed','#dceafe')])
        self.hint=tk.StringVar(value='Point to a setting for help. Changes apply the next time you start Arbiter.')
        self.status=tk.StringVar(value='Ready. Launch Mad Max and connect one controller.')
        self.status_var=self.status
        self.status=lang.StatusProxy(self.status)
        self.logo=tk.PhotoImage(file=str(ICON.with_name('brand.png')))
        draw_title(self,root,'MADHaptics    /    Arbiter 2.5.5',self.close,True)
        strip=tk.Frame(root);strip.pack(fill='x')
        def dropdown(label):
            b=tk.Menubutton(strip,text=label,padx=5,relief='flat')
            b.pack(side='left')
            m=tk.Menu(b,tearoff=False,background='white',foreground='black',selectcolor='#165681')
            b.configure(menu=m)
            return m
        file=dropdown('File')
        if self.capturing:file.add_command(label='Open captures',command=self.open_captures)
        file.add_checkbutton(label='Show terminal',variable=self.show_terminal,command=self.console.toggle)
        file.add_separator()
        file.add_command(label='Save settings',command=self.save)
        # Rust ASI RC3 failed gameplay testing. Keep export_asi dormant until parity is verified.
        file.add_command(label='Restore intended defaults',command=lambda:self.apply(prefs.BASE))
        file.add_separator();file.add_command(label='Exit',command=self.close)
        lang.menu(self,dropdown)
        skins=dropdown('Skins')
        for name in NAMES:skins.add_radiobutton(label=name,value=name,variable=self.skin,command=self.change_skin)
        self.hardware_button=tk.Button(strip,text='Experimental Hardware',padx=4,command=self.hardware)
        self.hardware_button.pack(side='left')
        for label,action in [('Troubleshoot',troubleshoot),('About',about)]:
            tk.Button(strip,text=label,padx=4,command=lambda fn=action:fn(self)).pack(side='left')
        self.captions={}
        self.reasons={}
        self.body=tk.Frame(root)
        self.body.pack(fill='both',expand=True,padx=4,pady=(10,0))
        self.body.grid_propagate(False)
        self.body.grid_rowconfigure(0,weight=1)
        self.left=home=controller=impulses=weapons=tk.Frame(self.body)
        self.right=foot=program=tk.Frame(self.body)
        for n in (0,1):self.body.grid_columnconfigure(n,weight=1,uniform='column')
        self.columns()
        box=self.group(controller,'Controller')
        self.check(box,'adapt','Two-motor adaptation (experimental)')
        self.combo(box,'backend','Hardware output')
        self.combo(box,'gain','Rumble strength',('Default','Low','Medium','High','MAD'))
        box=self.group(impulses,'Impulse haptics (Intended)')
        for k,title in [('vehicle_triggers','Vehicle'),('combat_triggers','Combat Impulse Haptics'),('movement_triggers','Movement and interactions')]:self.check(box,k,title)
        self.combo(box,'counter','Counter Vibrations')
        self.combo(box,'telegraph_intensity','Counter Telegraph')
        box=self.group(home,'Driving')
        self.combo(box,'driving_feel','Driving feel')
        self.combo(box,'trigger_strength','Impulse Strength')
        self.check(box,'drive_cruise','Adaptive Cruising')
        self.check(box,'drive_turbulence','High-Speed Turbulence')
        self.check(box,'strong_rpm','Strong RPM kicks')
        self.check(box,'top_pressure','Stronger Top Speed Pressure')
        self.check(box,'boost_haptics','Boost Haptics')
        self.check(box,'strong_ramming','Stronger Ramming Effect')
        self.combo(box,'fifth_gear_intensity','Legacy fifth gear')
        self.check(box,'pressure','Legacy fifth gear surge')
        box=self.group(foot,'On foot (Intended)')
        for k,title in [('basic','Basic hits and weapon fallback'),('stronger_final_blows','Stronger Final Blows'),('strangle','Stealth strangle'),('topdog','Top Dog executions (experimental)'),('food','Eating food'),('drink','Drinking'),('fuel','Fueling'),('refill','Water refill (low sources and taps)'),('jump','Jump'),('flash','Flashlight click'),('climbing','Climbing'),('ladders','Ladder Vibrations'),('zipline','Zipline vibrations'),('strong_zipline','Stronger zipline effect')]:self.check(box,k,title)
        self.combo(box,'combat_intensity','Basic hit rumble')
        self.combo(box,'evade','Evade')
        self.combo(box,'adrenaline','Adrenaline heartbeat')
        box=self.group(weapons,'Weapon feedback')
        self.check(box,'thunder_execution','Thunderstick executions')
        self.check(box,'shotgun_reload','Shotgun reload')
        for k in ('shotgun','sniper'):self.combo(box,k,k.title())
        box=self.group(program,'Program')
        for k,title in [('auto_scan','Auto Scan for Mad Max'),('auto_tray','Minimize to tray after connecting'),('auto_close','Close on disconnection (Game exit)')]:self.check(box,k,title)
        for k,title in [('diagnostics','Detailed diagnostics (keep sessions)'),('verbose','Detailed diagnostic terminal')]:self.check(box,k,title)
        self.surprise=surprise.Button(prefs.LEGACY.with_name('videos.txt'))
        self.fun=None
        def interrupt(e):
            if e.widget!=self.fun:self.surprise.count=0
        root.bind_all('<ButtonPress>',interrupt,add='+')
        root.bind_all('<KeyPress>',interrupt,add='+')
        self.description(root,3)
        bar=tk.Frame(root);bar.pack(fill='x',padx=8,pady=3)
        ttk.Button(bar,text='Create Shortcut',command=self.launch.shortcut).pack(side='left')
        self.go=ttk.Button(bar,style='Launch.TButton',text='Start Arbiter',command=self.start);self.go.pack(side='right')
        self.end=ttk.Button(bar,text='Stop and restore',state='disabled',command=self.stop);self.end.pack(side='right',padx=6)
        tk.Label(root,textvariable=self.status_var,anchor='w',relief='sunken',bd=1,width=1,padx=5).pack(fill='x',side='bottom')
        try:self.apply(prefs.load())
        except Exception as e:self.apply(prefs.BASE);messagebox.showwarning('Settings',str(e))
        lang.apply(self)
        root.bind("<Map>",lambda e:root.after_idle(compact_ui.fit,self) if e.widget==root else None,add="+")
        if lang.code!='en':
            self.hint.set(tr('Settings'))
            self.status.set('Ready')
        self.config_only='--config-only' in sys.argv
        if self.config_only:
            self.hardware_button.configure(state='disabled')
            self.go.configure(state='disabled')
            self.status.set('MADHaptics.ini · '+tr('Settings'))
        else:root.after(2000,self.launch.scan)
        root.protocol('WM_DELETE_WINDOW',self.close);root.after(90,self.poll)
    def change_skin(self):
        restyle(self,self.root)
        self.columns()
        self.root.after_idle(compact_ui.fit,self)
        if hasattr(self,'data') and hasattr(self,'loaded'):self.sync_driving()
        if self.console.window:self.console.window.chrome.redraw()
    def columns(self):
        for n,w in enumerate((self.left,self.right)):
            w.grid(row=0,column=1-n if lang.rtl() else n,sticky='nsew',padx=2)
    def description(self,parent,lines):
        frame=tk.Frame(parent,height=lines*16+6)
        frame.pack(fill='x',padx=10);frame.pack_propagate(False)
        lab=tk.Label(frame,width=1,textvariable=self.hint,anchor='w',justify='left',padx=7,pady=3,wraplength=420,relief='sunken',bd=1)
        lab.is_hint=True;lab.pack(fill='x',expand=True)
        frame.bind('<Configure>',lambda e:lab.configure(wraplength=max(100,e.width-20)))
    def group(self,parent,title):
        from skins import panel
        box=panel(parent,title)
        return box
    def bind(self,w,k):
        def explain(e):
            if k in self.reasons:
                reason=self.reasons[k]
                if lang.code=='en':
                    msg=('Turn off Experimental Hardware to use this setting.' if reason=='Experimental Hardware'
                         else 'Select '+reason+' under Driving feel.' if reason.startswith(('Legacy','Intended'))
                         else 'Enable '+reason+' to use this setting.')
                else:msg='↳ '+tr(reason)
            elif k=='timing':msg=tr('Food haptics timing')
            elif k=='driving_feel':msg=tr(FEEL_HELP[self.controls[k].current()])
            elif k=='backend' and self.controls['backend'].current()==2:
                msg='XInput has two motors. Supported trigger effects are translated into main motor feedback.'
            else:msg=tr(HELP[k])
            self.hint.set(msg)
        for event in ('<Enter>','<FocusIn>'):w.bind(event,explain,add='+')
    def check(self,parent,k,label):
        if k=='food':
            row=tk.Frame(parent)
            row.pack(fill='x')
            self.timing=tk.Button(row,text='Timing...',command=self.food_timing,pady=0,bd=1)
            self.timing.pack(side='right')
            self.bind(self.timing,'timing')
            parent=row
        v=self.vars[k]=tk.BooleanVar()
        w=self.controls[k]=tk.Checkbutton(parent,variable=v,text=label,anchor='w',selectcolor='white',command=lambda:self.changed(k))
        w.configure(pady=0,bd=0,highlightthickness=1);w.pack(fill='x');self.bind(w,k)
    def combo(self,parent,k,label,labels=None):
        row=tk.Frame(parent);row.pack(fill='x',pady=0)
        caption=self.captions[k]=tk.Label(row,text=label,anchor='w',padx=0,pady=0)
        labels=labels or prefs.LABELS[k]
        w=self.controls[k]=ttk.Combobox(row,state='readonly',exportselection=False,values=labels,width=16,font=('Segoe UI',-12))
        if k=='trigger_strength':
            self.strength_tips=compact_ui.StrengthTips(w,prefs.VALUES[k])
        w.pack(side='right');caption.pack(side='left',fill='x',expand=True)
        def selected(event):
            self.changed(k)
            w.after_idle(lambda:w.selection_clear() if w.winfo_exists() else None)
        w.bind('<<ComboboxSelected>>',selected)
        w.bind('<FocusOut>',lambda e:w.selection_clear(),add='+')
        self.bind(w,k);self.bind(caption,k)
    def beep(self,active):
        if active==self.active:return
        self.active=active
        if os.name=='nt':
            import threading,winsound
            def play():
                try:winsound.Beep(880 if active else 520,95)
                except RuntimeError:pass
            threading.Thread(target=play,daemon=True).start()
    def changed(self,k):
        v=self.vars
        if k=='combat_triggers':
            c=self.controls['counter']
            if not v[k].get():self.remember=c.current();c.current(3)
            elif self.remember is not None:c.current(self.remember);self.remember=None
        if k in ('auto_scan','auto_tray','auto_close'):
            if k=='auto_scan':
                self.launch.reset_scan()
                self.launch.paused=False
                self.status.set('Auto Scan enabled.' if v[k].get() else 'Auto Scan off. Click Start to connect.')
            if k=='auto_tray' and not v[k].get():self.launch.cancel()
            try:
                saved=prefs.load()
                saved[k]=v[k].get()
                prefs.save(saved)
            except (ValueError,OSError) as e:self.status.set('Unable to save preference. '+str(e))
        if k=='counter':self.remember=None
        if self.forced:v['adapt'].set(True)
        if k=='gain':self.data['native_intensity']=prefs.SIMPLE[self.controls[k].current()]
        if k=='backend':self.forced=False
        if k=='driving_feel':self.sync_driving();self.hint.set(tr(FEEL_HELP[self.controls[k].current()]))
        self.sync_driving()
    def sync_driving(self):
        v=self.vars
        self.reasons=blocked(self.controls['driving_feel'].current()>0,v['vehicle_triggers'].get(),
            v['basic'].get(),v['food'].get(),self.data.get('experimental','off')!='off',v['diagnostics'].get())
        if not v['zipline'].get():self.reasons['strong_zipline']='Zipline vibrations'
        for key in ('strong_rpm','top_pressure'):
            if self.controls['driving_feel'].current()!=2:self.reasons[key]='Intended'
            elif not v['vehicle_triggers'].get():self.reasons[key]='Vehicle'
        for k in ('strong_rpm','top_pressure','strong_zipline','pressure','fifth_gear_intensity','trigger_strength','drive_cruise','drive_turbulence',
                  'combat_intensity','timing','adapt','backend','verbose'):
            w=self.timing if k=='timing' else self.controls[k]
            disabled=k in self.reasons
            w.configure(state='disabled' if disabled else 'readonly' if k in self.captions else 'normal')
            if k in self.captions:self.captions[k].configure(state='disabled' if disabled else 'normal')
    def sync_gain(self):
        n=self.data['native_intensity']
        self.controls['gain'].current(prefs.SIMPLE.index(n) if n in prefs.SIMPLE else 0)
    def open_captures(self):
        from capture_stream import folder
        try:
            folder().mkdir(parents=True,exist_ok=True)
            os.startfile(str(folder()))
        except OSError as exc:messagebox.showerror('Arbiter Capture',str(exc))
    def export_asi(self):
        path=filedialog.asksaveasfilename(initialfile='MADHaptics.ini',defaultextension='.ini',filetypes=[('INI','*.ini')])
        if path:
            try:
                asi_config.export(path,self.values())
                self.status.set(tr('Export ASI settings')+' ✓')
            except Exception as exc:messagebox.showerror(tr('Error'),str(exc))
    def food_timing(self):
        import meal_dialog
        meal_dialog.show(self)
    def hardware(self):
        if self.config_only:return
        if self.launch.busy or self.worker and self.worker.is_alive():
            messagebox.showinfo('Experimental Hardware','Stop Arbiter before changing or testing hardware.')
            return
        from experimental_panel import show
        show(self)
    def hardware_label(self):
        current=self.data.get('experimental','off')
        if getattr(self,'config_only',False):self.hardware_button.configure(state='disabled')
        self.hardware_button.configure(text=tr('Experimental Hardware')+(' • '+current.upper() if current!='off' else ''))
        self.sync_driving()
        if self.skin.get()=='Wasteland' and lang.code!='zorp' and 'menu_tile' in vars(self.hardware_button):
            from skins import menu_surface
            menu_surface(self.hardware_button,True)
    def apply(self,data):
        data=dict(data,native=True,redirect='on')
        data.setdefault('trigger_strength','dev_mix')
        if data.get('drive_strength') in prefs.VALUES['trigger_strength']:data['trigger_strength']=data['drive_strength']
        data['driving_feel']=prefs.feel(data)
        self.data=dict(data);self.remember=None
        self.skin.set(data.get('skin','Wasteland'));self.change_skin()
        for k,v in self.vars.items():
            x=data.get(k)
            v.set(data['output']==k if k=='adapt' else x is True or x=='on')
        for k,w in self.controls.items():
            if k not in self.vars and k!='gain':w.current((prefs.FEELS if k=='driving_feel' else prefs.VALUES[k]).index(data[k]))
        self.loaded=True
        self.sync_gain();self.hardware_label()
    def values(self):
        data=self.data.copy();data['skin']=self.skin.get()
        for k,w in self.controls.items():
            if k in ('adapt','gain'):continue
            if k in self.vars:
                x=self.vars[k].get()
                data[k]=x if isinstance(prefs.BASE[k],bool) else 'on' if x else 'off'
            else:data[k]=(prefs.FEELS if k=='driving_feel' else prefs.VALUES[k])[w.current()]
        data['output']='adapt' if self.vars['adapt'].get() and not self.forced else 'normal'
        if 'driving_feel' in data:prefs.select(data,data.pop('driving_feel'))
        return data
    def save(self):
        try:prefs.save(self.values());self.status.set('Settings saved. Changes apply on the next Start.');return True
        except OSError as e:messagebox.showerror('Save settings',str(e));return False
    def start(self):
        if self.config_only:return
        if self.launch.busy or self.worker and self.worker.is_alive():return
        data=self.values()
        if not self.launch.scan_start:self.launch.reset_scan()
        self.launch.paused=False
        if not self.save():self.launch.paused=True;return
        from experimental_output import needs_wire,WIRE_NOTICE
        if needs_wire(data['experimental']):
            self.launch.paused=True
            self.status.set(tr(WIRE_NOTICE))
            messagebox.showwarning(tr('Experimental Hardware'),tr(WIRE_NOTICE),parent=self.root)
            return
        self.launch.manual=False
        self.launch.busy=True
        self.verbose=data['diagnostics'] and data['verbose']
        self.worker=self.worker_type(self.q,True,data['evade'])
        if self.capturing:self.worker.capture_profile=data.copy()
        self.worker.diagnostics=data['diagnostics'];self.worker.basic_pref=data['basic']
        self.worker.engine.configure(data)
        if data['experimental']!='off':
            self.worker.experimental=data.copy()
        self.console.say('Starting Arbiter | Diagnostics '+('on' if data['diagnostics'] else 'off'))
        self.go.configure(state='disabled');self.end.configure(state='normal');self.worker.start()
    def stop(self):
        self.launch.manual=self.launch.paused=True
        self.launch.cancel()
        if self.worker:self.worker.stop();self.status.set('Stopping Arbiter...')
    def poll(self):
        self.launch.pump()
        if self.launch.closing:return
        for _ in range(200):
            try:k,v=self.q.get_nowait()
            except queue.Empty:break
            if k=='capture':
                self.root.title('Arbiter Capture · '+v)
                self.console.say(v)
            elif k=='controller':
                name,n,mode=v
                if getattr(self.worker,'experimental',None):
                    self.console.say(f'{name} | {n} channels | {mode}')
                    self.status.set(f'{name} • {mode}')
                    continue
                self.forced=n==2 and self.worker.engine.cfg['output']=='normal'
                self.vars['adapt'].set(mode=='adapt')
                self.console.say(f'{name} | {n} channels | {mode}')
            elif k=='status':
                self.status.set(str(v)[:105])
                if str(v).startswith('Arbiter 2.5.5 active'):self.beep(True);self.launch.ready()
                if str(v).startswith(('Error','ERROR','Stopped','Arbiter 2.5.5','Opening','Initializing','Installing')):self.console.say(v)
                if str(v).startswith(('Error','ERROR')):self.status.set('Open Troubleshoot for tips. '+str(v)[:72])
            elif k=='info' or (k=='log' and self.verbose):self.console.say(v)
            elif k=='finished':
                self.go.configure(state='normal');self.end.configure(state='disabled');self.beep(False);self.launch.ended()
        if self.worker and (self.capturing or self.worker.diagnostics) and self.worker.is_alive() and os.name=='nt':
            import ctypes
            down=bool(ctypes.windll.user32.GetAsyncKeyState(0x77)&0x8000)
            if down and not getattr(self,'f8',False):
                try:self.worker.test_labels.put_nowait('F8 marker')
                except queue.Full:pass
            self.f8=down
        self.root.after(90,self.poll)
    def close(self):
        if getattr(self,'hardware_test',False):
            self.root.after(150,self.close);return
        self.launch.shutdown()
        if self.worker and self.worker.is_alive():self.stop();self.root.after(150,self.close)
        else:self.root.destroy()
