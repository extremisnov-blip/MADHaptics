import ctypes,json,locale,sys,re,os
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from easter import selection,toast
import settings_panel as prefs

DIR=Path(__file__).with_name('locales')
PACKS={}
for path in sorted(DIR.glob('*.json')):
    try:
        pack=json.loads(path.read_text(encoding='utf-8'))
        if isinstance(pack.get('strings'),dict) and isinstance(pack.get('name'),str):PACKS[path.stem]=pack
    except (OSError,ValueError,AttributeError):pass

def match(tag):
    fields=tag.lower().replace('_','-').split('-')
    lang=fields[0]
    if lang=='zh':return 'zh-TW' if set(fields)&{'tw','hk','mo','hant'} else 'zh-CN'
    if lang=='pt':return 'pt-BR'
    return lang if lang in PACKS else 'en'

def detect():
    try:
        if sys.platform=='win32':
            return match(locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(),'en'))
        return match(locale.getlocale()[0] or 'en')
    except (OSError,AttributeError,ValueError):return 'en'

def saved(path):
    try:
        name=path.read_text(encoding='utf8').strip()
        return name if name in PACKS else 'en'
    except (OSError,UnicodeError):return detect()

PREF=prefs.PATH.with_name('arbiter-language.txt')
code=saved(PREF if PREF.exists() else prefs.LEGACY.with_name(PREF.name))
def rtl():return PACKS.get(code,{}).get('rtl',False)
def tr(s):
    if code=="en" and s=="Very Low (50%)":return s
    if code=='en':
        return {
                'Legacy fifth gear':'Legacy 5th gear','MInput automatic':'MInput auto',
                'SDL3 HID (experimental)':'SDL3 HID (test)','Falls and bailouts only':'Falls & bailouts',
                'Conservative (Intended)':'Conservative','Intended (400 ms)':'Intended · 400 ms',
                'Medium (300 ms)':'Medium · 300 ms','Water refill (low sources and taps)':'Water refill',
                'Trigger strength':'Trigger strength','Stealth strangle (experimental)':'Stealth strangle',
                'On foot (Intended)':'On foot (Intended)'}.get(s,PACKS.get('en',{}).get('strings',{}).get(s,s))
    strings=PACKS.get(code,{}).get('strings',{})
    if isinstance(strings.get(s),str) and strings[s].strip():return strings[s]
    if code=='en' or not s:return PACKS.get('en',{}).get('strings',{}).get(s,s)
    if s in ('MAD','MAX','Windows XP','Windows 98','Glossy','Wasteland'):return s
    if s.startswith('Two-motor adaptation'):return tr('Adapt to two motors')+' ('+tr('Experimental')+')'
    if s.startswith('MInput automatic'):return 'MInput · '+tr('Default')
    if s=='X1nput direct':return 'X1nput'
    if s=='XInput (2 motors)':return 'XInput · 2'
    if s=='SDL3 HID (experimental)':return 'SDL3 HID · '+tr('Experimental')
    if s=='Reset to 0 ms':return '↺ 0 ms'
    if s=='Food haptics timing':return tr('Eating food')+' · '+tr('Timing')
    if s=='Timing...':return tr('Timing')+'…'
    if s.startswith('Experimental Hardware •'):return tr('Experimental Hardware')+s[len('Experimental Hardware'):]
    for key in ('Save','Import','Export'):
        if s.startswith(key+' settings'):return tr(key)+' · '+tr('Settings')
    if s=='Export ASI settings':return tr('Export')+' · '+tr('Settings')+' ASI'
    if s=='Intended 0.5':return tr('Intended')+' 0.5'
    if s=='Impulse Strength':return tr('Trigger strength')
    if s=='Very Low (50%)':return tr('Lowest (50%)')
    if s=='Lowest (50%)':return '−− 50%'
    if s=='Very High (200%)':return '++ 200%'
    if s=='Conservative (Intended)':return tr('Intended')
    if s=='Standard':return tr('Default')
    if s=='Intense':return tr('High')
    if s=='Off (Experimental)':return tr('Off')+' ('+tr('Experimental')+')'
    m=re.fullmatch(r'(.+) \((.+)\)',s)
    if m:return tr(m[1])+' ('+tr(m[2])+')'
    if s[-2:] in (' 1',' 2'):return tr(s[:-2])+s[-2:]
    if code=='zorp':
        words=['Vorp','zorp','ziggity','zoop','binted','borp','glorp','bogos']
        return ' '.join(words[(ord(c)+i)%8] for i,c in enumerate(s[:min(12,1+len(s)//6)]))
    return s

def choose(app,new):
    global code
    try:
        PREF.parent.mkdir(parents=True,exist_ok=True)
        tmp=PREF.with_suffix('.tmp')
        tmp.write_text(new,encoding='utf8')
        os.replace(tmp,PREF)
    except OSError as exc:
        app.lang.set(code)
        tk.messagebox.showerror(tr('Error'),str(exc))
        return
    code=new
    apply(app)
    app.status.set('Ready' if not app.launch.busy else 'Connected')
    app.hint.set(tr('Settings')+' · '+PACKS[new]['name'])
    session=getattr(getattr(app.worker,'suppress',None),'session',None)
    toast(app.root,selection(new,getattr(session,'pid',None)))

def menu(app,dropdown):
    box=dropdown('Language')
    app.lang=tk.StringVar(app.root,value=code)
    for i,(key,pack) in enumerate(sorted(PACKS.items(),key=lambda x:(x[0]!='en',x[0]))):
        box.add_radiobutton(label=pack['name'],value=key,variable=app.lang,columnbreak=i==14,
                            command=lambda key=key:choose(app,key))
    box.languages=True

def apply(app):
    def visit(w):
        if isinstance(w,tk.Toplevel) or getattr(w,'is_surface',False):return
        if isinstance(w,tk.Menu):
            if not getattr(w,'languages',False):
                for i in range((w.index('end') or 0)+1):
                    if w.type(i)=='separator':continue
                    if not hasattr(w,'source'):w.source={}
                    label=w.source.setdefault(i,w.entrycget(i,'label'))
                    w.entryconfigure(i,label=tr(label))
            return
        if isinstance(w,ttk.Combobox):
            idx=w.current()
            if not hasattr(w,'original_choices'):w.original_choices=tuple(w['values'])
            labels=tuple(map(tr,w.original_choices))
            w.configure(values=labels,width=16,justify='right' if rtl() else 'left')
            if idx>=0:w.current(idx)
        elif isinstance(w,(tk.Button,tk.Menubutton,tk.Checkbutton,tk.Label,tk.LabelFrame,ttk.Button)):
            if not isinstance(w,tk.LabelFrame) and 'textvariable' in w.keys() and str(w.cget('textvariable')):return
            if not hasattr(w,'source_label'):w.source_label=w.cget('text')
            if w.source_label:w.configure(text=tr(w.source_label))
            if isinstance(w,tk.Checkbutton):w.configure(anchor='e' if rtl() else 'w')
        for child in w.winfo_children():visit(child)
    for child in app.root.winfo_children():visit(child)

    app.change_skin()
    app.hardware_label()
    app.root.update_idletasks()
    app.columns()

def status(text):
    if code=='en':return text
    for prefix,key in [('Settings saved','Saved. Applies on next Start.'),('Waiting','Waiting for game'),
            ('Mad Max detected','Waiting for game'),('Arbiter 2.5.5 active','Connected'),
            ('Stopped','Stopped'),('Stopping','Stopped'),('Opening','Controller'),
            ('Initializing','Start Arbiter'),('Installing','Start Arbiter'),
            ('Auto Scan','Auto Scan for Mad Max'),('Open Troubleshoot','Troubleshoot'),
            ('ERROR','Error'),('Error','Error')]:
        if text.startswith(prefix):
            return tr(key)+(' · '+text if key in ('Error','Troubleshoot') and code!='zorp' else '…' if prefix in ('Installing','Initializing','Opening','Stopping') else '')
    return tr(text)

class StatusProxy:
    def __init__(self,var):self.var=var
    def __str__(self):return str(self.var)
    def set(self,value):self.var.set(status(str(value)))
    def get(self):return self.var.get()
