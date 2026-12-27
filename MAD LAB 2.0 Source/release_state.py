"""Portable presentation bounds and connection-specific controller review cache."""
import json, hashlib, math, os, tempfile, re
from pathlib import Path

def read_json(path, default=None):
    try:
        value=json.loads(Path(path).read_text(encoding='utf-8-sig'))
        return value if isinstance(value,dict) else (default if default is not None else {})
    except (OSError,ValueError):return default if default is not None else {}

def write_json(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=path.name+'.',suffix='.tmp')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(value,f,indent=2)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def device_key(rows,backend):
    # A shared VID/PID cannot prove model or unit. Don't transfer approvals between modes/firmware/backends.
    if backend is None or not isinstance(rows,list):return None
    ids=sorted(set((str(x.get('vendor_id')),str(x.get('product_id')),str(x.get('release_number')),str(x.get('bus')),str(x.get('product'))) for x in rows if isinstance(x,dict) and x.get('module')=='HID' and isinstance(x.get('vendor_id'),int)))
    if len(ids)!=1:return None
    return hashlib.sha256(json.dumps([ids,backend.name,backend.channels],sort_keys=True).encode()).hexdigest()

def lookup_review(path,rows,backend):
    key=device_key(rows,backend)
    data=read_json(path)
    record=data.get('devices',{}).get(key) if key and isinstance(data.get('devices'),dict) else None
    return record if isinstance(record,dict) else None

def save_review(path,rows,backend,record):
    key=device_key(rows,backend)
    if not key:return False
    data=read_json(path);data['schema']=1
    if not isinstance(data.get('devices'),dict):data['devices']={}
    data['devices'][key]=record;write_json(path,data);return True

def parse_pts(text):
    text=text.strip()
    if not re.fullmatch(r'\d+(?::[0-5]?\d){0,2}(?:\.\d{1,3})?',text):raise ValueError('Use seconds, MM:SS.mmm or HH:MM:SS.mmm.')
    parts=text.split(':');seconds=0
    for part in parts:seconds=60*seconds+float(part)
    if not math.isfinite(seconds) or seconds>172800:raise ValueError('Timestamp out of range.')
    return round(seconds*1000)

def format_pts(ms):
    ms=max(0,round(ms));return f'{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d}.{ms%1000:03d}'

def bounds(offset,duration,media_duration,record=None):
    lo=max(0,round(offset));hi=min(round(offset+duration),int(media_duration))
    if hi<=lo:return lo,lo
    if record and record.get('schema')==1:
        start,end=record.get('start_ms'),record.get('end_ms')
        if type(start) is int and type(end) is int and lo<=start<end<=hi:return start,end
    return lo,hi

def pts_path(capture):
    p=Path(capture);return p.with_name(p.name.removesuffix('.haptics.json')+'.pts.json')
