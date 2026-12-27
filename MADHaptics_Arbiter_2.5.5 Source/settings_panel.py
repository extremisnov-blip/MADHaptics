"""Arbiter 2.5.5 preferences. All changes apply at session start."""
from pathlib import Path
import sys,json,os
from integration import INITIAL,CHOICES
from intensity_settings import DISPLAY,validate,OPTIONS

LEGACY=Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().with_name('arbiter25-settings.json')
def documents():
    if os.name=='nt':
        import ctypes
        buf=ctypes.create_unicode_buffer(32768)
        if ctypes.windll.shell32.SHGetFolderPathW(None,5,None,0,buf)==0 and buf.value:
            return Path(buf.value)
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as key:
                return Path(os.path.expandvars(winreg.QueryValueEx(key,'Personal')[0]))
        except OSError:pass
    return Path.home()/'Documents'

PATH=documents()/'MADHaptics Settings'/LEGACY.name
BASE=dict(INITIAL,auto_scan=True,auto_tray=True,auto_close=True,skin='Wasteland',native=True,basic=True,evade='all',fifth_gear_intensity='conservative',diagnostics=False,verbose=False)
VALUES=dict(CHOICES,skin=('Wasteland','Glossy','Windows XP','Windows 98'),evade=('on','off'))
BASE.update(road="classic",food=True,shotgun_reload=True,strangle=True,topdog=True,trigger_strength='dev_mix',driving_design='texture',drive_strength='calculated',drive_strong_climb='on',experimental='off',translate=True,adaptive=True,shifts=True,pads=True)
BASE.update(stronger_final_blows=True,boost_haptics=True,evade='on',ladders=True,thunder_execution=True,strong_ramming=False,strong_rpm=True,top_pressure=True)
from food25 import TIMING
FOOD_DEFAULTS={key:default for key,_,default in TIMING.values()}
from food25 import PART_DEFAULTS
FOOD_DEFAULTS.update(PART_DEFAULTS)
BASE.update(FOOD_DEFAULTS)
VALUES.update({key:range(-1000,1001,10) for key in FOOD_DEFAULTS})
VALUES.update(experimental=('off','ds4','sense','steam_deck','steam_controller','virtual'))
LABELS=dict(DISPLAY,fifth_gear_intensity=('Standard','Intense','Conservative (Intended)'),road=('New (Intended)','Legacy'),counter=('Intended (400 ms)','Medium (300 ms)','Low (200 ms)','Off'),
    adrenaline=('Full (Intended)','Falls and bailouts only','Off'),backend=('MInput automatic','X1nput direct','XInput (2 motors)','SDL3 HID (experimental)'),
    evade=('ON (Intended)','OFF'),telegraph_intensity=('Off (Intended)','Lowest','Medium','High'),
    combat_intensity=('Default','Medium','High','MAD','MAX'))
LABELS.update(driving_design=('Texture (New test)','Legacy 2.0'),drive_strength=('Very Low (50%)','Low (75%)','Default (Intended)','Recommended','High (150%)','Very High (200%)','Calculated'))
for k in ('shotgun','sniper'):LABELS[k]=('Default (Intended)','Medium (75%)','Low (50%)','Native','Off (Experimental)')
FEELS=('legacy','intended','intended2')
VALUES.update(trigger_strength=('lowest','low','default','high','very_high','dev_mix'))
LABELS.update(driving_feel=('Legacy','Intended 0.5','Intended'),trigger_strength=('Lowest (50%)','Low (75%)','Default (100%)','High (150%)','Very High (200%)',"Dev's Mix"))
def feel(data):
    if data.get('driving_design')=='legacy':return 'legacy'
    return 'intended2' if data.get('drive_strength')=='calculated' else 'intended'
def select(data,name):
    if name not in FEELS:raise ValueError('Unknown driving feel')
    data.update(driving_design='legacy' if name=='legacy' else 'texture',
                drive_strength='recommended' if name=='intended' else 'calculated',
                road='classic',drive_strong_climb='on')
    return data
SIMPLE=('default','low','high','very_high','mad_max')
def read_profile(data):
    if not isinstance(data,dict) or not BASE.keys() & data.keys():raise ValueError('Choose an Arbiter settings file.')
    data=dict(data)
    if data.get('evade') in ('all','outside'):data['evade']='on'
    if data.get('experimental')=='steam':data['experimental']='steam_deck'
    if data.get('evade')=='off':data['evade']='off'
    data.pop('enhanced_boost',None)
    # Retire the two old factory corrections. Keep user overrides and fine timing.
    if data.get('version')=='2.5':
        for key in ('food_maggots_ms','food_critter_ms'):
            if data.get(key)==-200:data[key]=0
    if data.get('output')=='mix':data['output']='adapt'
    if 'driving_feel' in data:select(data,data['driving_feel'])
    elif 'driving_design' not in data and 'road' in data:data['driving_design']='legacy'
    modern=any(k in data for k in ('road','impulses','climbing','evade','counter'))
    out=BASE.copy()
    if not modern:out.update(validate(data))
    elif data.get('schema',1)!=1:raise ValueError('Unsupported settings version')
    for k in BASE:
        if k not in data or (not modern and k in OPTIONS):continue
        v=data[k]
        if k in FOOD_DEFAULTS and type(v) is not int:raise ValueError('Invalid '+k)
        if not (isinstance(v,bool) if isinstance(BASE[k],bool) else v in VALUES[k]):raise ValueError('Invalid '+k)
        out[k]=v
    # A pre-Arbiter profile must never silently opt into HUD warnings.
    if 'telegraph_intensity' not in data:out['telegraph_intensity']='off'
    old=out['impulses']
    if old!='all':
        out['vehicle_triggers']='on' if old=='vehicle' else 'off'
        out['movement_triggers']=out['combat_triggers']='on' if old=='foot' else 'off'
    out['impulses']='all'
    if out['combat_triggers']=='off' and 'counter' not in data:out['counter']='off'
    for key in ('custom_intensity','vehicle_intensity'):
        out[key]=BASE[key]
    if out['native_intensity'] not in SIMPLE:
        out['native_intensity']='default'
    if 'fifth_gear_intensity' not in data:out['fifth_gear_intensity']='conservative'
    if out['driving_design']=='legacy':
        out.update(road='classic',drive_strength='calculated',drive_strong_climb='on')
    out.update(native=True,redirect="on")
    return out
def public(data):
    result=read_profile(data)
    result['driving_feel']=feel(result)
    for k in ('drive_strength','drive_strong_climb','driving_design','road'):result.pop(k,None)
    result.update(schema=1,version='2.5.5')
    return result
def load():
    try:return read_profile(json.loads(PATH.read_text(encoding='utf-8-sig')))
    except FileNotFoundError:
        if not LEGACY.is_file():return BASE.copy()
        values=read_profile(json.loads(LEGACY.read_text(encoding='utf-8-sig')))
        try:save(values)
        except OSError:pass
        return values
def save(values,path=None):
    path=path or PATH
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(public(values),indent=2),encoding='utf8')
    os.replace(tmp,path)
