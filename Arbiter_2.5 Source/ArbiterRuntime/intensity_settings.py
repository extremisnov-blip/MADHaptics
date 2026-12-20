"""Versioned shared settings and pure logical intensity functions."""
import json, os, sys, tempfile
from pathlib import Path
NATIVE_GAINS={'default':1.,'low':1.25,'high':1.50}
VERY_HIGH=('very_high_of','very_high_iv','very_high')
MAD_MODES=('mad_max_of','mad_max_iv','mad_max')
NATIVE_OPTIONS=tuple(NATIVE_GAINS)+VERY_HIGH+MAD_MODES
COMBAT_GAINS={'default':1.,'medium':1.30,'high':1.50,'mad':1.80}
COMBAT_OPTIONS=tuple(COMBAT_GAINS)+('max',)
COMBAT_BOOST_LABELS=frozenset(('light','medium','heavy','critical','counter_hit'))
CUSTOM_GAINS={'default':1.,'low':.75,'lowest':.50}
VEHICLE_GAINS={'default':1.,'low':.75,'high':1.25,'off':0.}
TELEGRAPH_OPTIONS=('off','lowest','medium','high')
FIFTH_OPTIONS=('default','intense','conservative')
DEFAULTS={'native_intensity':'default','custom_intensity':'default','combat_intensity':'high','telegraph_intensity':'medium','fifth_gear_intensity':'default','vehicle_intensity':'default'}
OPTIONS={'native_intensity':NATIVE_OPTIONS,'custom_intensity':tuple(CUSTOM_GAINS),'combat_intensity':COMBAT_OPTIONS,'telegraph_intensity':TELEGRAPH_OPTIONS,'fifth_gear_intensity':FIFTH_OPTIONS,'vehicle_intensity':tuple(VEHICLE_GAINS)}
LABELS={'native_intensity':'Native rumble — original game vibration ONLY','custom_intensity':'Custom haptics','combat_intensity':'Combat haptics','telegraph_intensity':'Normal telegraph intensity','fifth_gear_intensity':'5th Gear Intensity','vehicle_intensity':'Vehicle haptics'}
DISPLAY={'native_intensity':('Default','Low','High','Very High OF','Very High IV','Very High','Mad Max OF','Mad Max IV','Mad Max'), 'custom_intensity':('Default','Low','Lowest'),'combat_intensity':('Default','Medium','High (Intended)','MAD','MAX (Not recommended)'),'telegraph_intensity':('Off','Lowest','Medium (Intended)','High'),'fifth_gear_intensity':('Default (Intended)','Intense (Not recommended)','Conservative (Recommended)'),'vehicle_intensity':('Default','Low','High','OFF')}
DESCRIPTIONS={'native_intensity':('Original game vibration.','Original ×1.25.','Original ×1.5.','Original ×2 on foot.','Original ×2 in vehicle.','Original ×2 in both contexts.','Progressive curve on foot.','Progressive curve in vehicle.','Progressive curve in both contexts.'),'custom_intensity':('Authored intensity.','75% of authored intensity; gentle cues protected.','50% of authored intensity; gentle cues protected.'),'combat_intensity':('Original custom combat pulse.','Custom combat ×1.3.','Custom combat ×1.5.','Custom combat ×1.8.','Normalize authored combat peak to 100%; warnings unaffected.'),'telegraph_intensity':('Disable normal warning only.','Peak 10%.','Half original warning.','Original warning. Red warning and ready unaffected.'),'fifth_gear_intensity':('One full climb per first-gear acceleration cycle; repeats peak 35%, hold 20%, decay to 10%.','One full climb per first-gear acceleration cycle; repeats peak 55%, hold 35%, decay to 20%.','One full climb per first-gear acceleration cycle; repeats peak 20%, hold 10%, decay to 5%. All holds last four seconds.'),'vehicle_intensity':('Authored custom vehicle effects. Native unchanged.','Custom vehicle ×0.75. Native unchanged.','Custom vehicle ×1.25, capped at 100%. Native unchanged.','Disable custom vehicle effects only; native and combat remain available.')}
SCHEMA=1

def scope(setting,driving):
    return setting in ('mad_max','very_high') or setting.endswith('_iv' if driving else '_of')
def mad_active(setting,driving):
    return setting in VERY_HIGH+MAD_MODES and scope(setting,driving)
def scale_native(levels,setting,driving=False):
    def scale(v):
        if setting in MAD_MODES and scope(setting,driving):return min(100,round(2*v if v<=25 else 50+(v-25)*50/15))
        gain=2. if setting in VERY_HIGH and scope(setting,driving) else NATIVE_GAINS.get(setting,1.)
        return min(100,round(v*gain))
    return tuple(scale(v) for v in levels)
def scale_combat(levels,setting,label,peak=None):
    gain=1.
    if label in COMBAT_BOOST_LABELS:
        gain=100/peak if setting=='max' and peak else COMBAT_GAINS.get(setting,1.)
    return tuple(min(100,round(v*gain)) for v in levels)
def scale_telegraph(value,setting):return round(value*{'off':0,'lowest':.125,'medium':.5,'high':1.}[setting])
def scale_custom(levels,setting):
    gain=CUSTOM_GAINS[setting]
    return tuple(max(min(v,10),round(v*gain)) for v in levels)
def scale_vehicle(levels,setting):
    return tuple(min(100,max(0,round(v*VEHICLE_GAINS[setting]))) for v in levels)
def cycle_setting(current,choices):
    keys=list(choices);return keys[(keys.index(current)+1)%len(keys)]
def validate(data):
    if not isinstance(data,dict):raise ValueError('Settings must be an object')
    version=data.get('schema',0)
    if version not in (0,SCHEMA):raise ValueError('Unsupported settings schema')
    out=DEFAULTS.copy()
    if version==0:
        # Historical names mean old doubled presets; preserve the old normal warning.
        out.update(combat_intensity='default',telegraph_intensity='high')
    for k,choices in OPTIONS.items():
        value=data.get(k,out[k])
        if version==0 and k=='native_intensity' and value in MAD_MODES:value=value.replace('mad_max','very_high')
        if value not in choices:raise ValueError(f'Invalid {k}: {value!r}')
        out[k]=value
    return out
def load_settings(path):
    if not path.exists():return DEFAULTS.copy()
    try:return validate(json.loads(path.read_text(encoding='utf-8-sig')))
    except (OSError,ValueError,TypeError) as e:
        print('Settings unreadable; using release defaults:',e,flush=True);return DEFAULTS.copy()
def save_settings(path,settings):
    values=validate({'schema':SCHEMA,**settings});path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.settings-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump({'schema':SCHEMA,**values},f,indent=2);f.write('\n')
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def settings_path():
    root=Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent
    portable=root/'settings.json';legacy=root/'Arbiter_Settings.json'
    try:
        fd,tmp=tempfile.mkstemp(dir=root);os.close(fd);os.unlink(tmp)
        path=portable
    except OSError:path=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'Arbiter'/'settings.json'
    if not path.exists():save_settings(path,load_settings(legacy) if legacy.exists() else DEFAULTS)
    return path
