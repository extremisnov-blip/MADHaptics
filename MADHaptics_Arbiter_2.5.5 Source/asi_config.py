"""Portable ASI profile v1. No DLL loading or automatic game-folder writes."""
import configparser,os,tempfile
from pathlib import Path
import settings_panel as prefs

def export(path,values):
    data=prefs.public(values)
    for key in ('stronger_final_blows','ladders','thunder_execution','strong_ramming','boost_haptics'):data.pop(key,None)
    data.pop("topdog",None)  # Rust RC2 rejects unknown keys.
    body='[MADHaptics]\n'+''.join(f'{k}={str(v).lower() if type(v)==bool else v}\n' for k,v in data.items())
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=Path(path).parent,delete=False) as tmp:
        tmp.write(body)
    try:os.replace(tmp.name,path)
    finally:Path(tmp.name).unlink(missing_ok=True)

def read(path):
    cfg=configparser.ConfigParser(interpolation=None,delimiters=('=',))
    with open(path,encoding='utf-8-sig') as stream:cfg.read_file(stream)
    if cfg.sections()!=['MADHaptics'] or cfg.defaults():raise ValueError('Expected [MADHaptics]')
    fields=cfg['MADHaptics']
    if fields.get('schema')!='1':raise ValueError('Unsupported ASI schema')
    data=prefs.public(prefs.BASE)
    for key,value in fields.items():
        if key not in data:raise ValueError('Unknown option '+key)
        if type(data[key]) is bool:
            if value.lower() not in ('true','false'):raise ValueError('Invalid '+key)
            value=value.lower()=='true'
        elif type(data[key]) is int:value=int(value)
        data[key]=value
    return prefs.read_profile(data)

def launch_profile(folder):
    try:return read(Path(folder)/'MADHaptics.ini')
    except (OSError,ValueError,configparser.Error):return prefs.BASE.copy()
