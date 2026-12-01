"""Independent capture library. All time in milliseconds, motors in percent."""
import bisect,json,math
from pathlib import Path
ZERO=(0,0,0,0)
TRACK={'native':1,'custom':2,'hybrid':3}
ORDER=['lt','rt','left_body','right_body']
MEDIA={'.mp4','.mkv','.mov','.webm'}

def number(v,lo,hi):return type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi

def load(path):
    if path.stat().st_size>100_000_000:raise ValueError('Timeline too large')
    d=json.loads(path.read_text(encoding='utf-8-sig'))
    if d.get('schema')!='hfmdk.timeline.v1' or d.get('motor_order')!=ORDER:raise ValueError('Unsupported schema/motor order')
    if not number(d.get('duration_ms'),1,86400000):raise ValueError('Invalid duration')
    if not number(d.get('video_start_ms',0),0,86400000):raise ValueError('Invalid video offset')
    frames=d['frames'];times=[]
    if not frames:raise ValueError('Empty timeline')
    for f in frames:
        if len(f)!=9 or not number(f[0],0,d['duration_ms']+1):raise ValueError('Invalid timestamp')
        if any(len(v)!=4 or not all(number(n,0,100) for n in v) for v in f[1:5]):raise ValueError('Invalid motor data')
        if len(f[5])!=2 or not all(n is None or number(n,0,255) for n in f[5]):raise ValueError('Invalid trigger pressure')
        if type(f[8]) is not bool:raise ValueError('Invalid ready flag')
        times.append(f[0])
    if times!=sorted(times):raise ValueError('Non-monotonic timeline')
    if d.get('replay_schema')==3:
        extra=d.get('replay_frames')
        if not isinstance(extra,list) or len(extra)!=len(frames) or not all(isinstance(r,dict) and isinstance(r.get('settings'),dict) and isinstance(r.get('replay'),dict) for r in extra):
            d.pop('replay_schema',None);d.pop('replay_frames',None)
    d['_times']=times
    return d

def frame(d,ms):
    if not d or not 0<=ms<d['duration_ms']:return None
    i=bisect.bisect_right(d['_times'],ms)-1
    if i<0:return None
    f=d['frames'][i]
    return f if f[8] and ms-f[0]<=100 else None

def catalog(root):
    root=root.resolve(); result=[]
    for p in sorted(root.rglob('*.haptics.json')):
        if not p.resolve().is_relative_to(root):continue
        stem=p.name[:-len('.haptics.json')]
        vids=[v for v in p.parent.iterdir() if v.is_file() and v.stem.casefold()==stem.casefold() and v.suffix.lower() in MEDIA and v.resolve().is_relative_to(root)]
        c={'title':stem,'path':p,'video':vids[0] if len(vids)==1 else None,'data':None,'error':None}
        try:
            c['data']=load(p);c['title']=c['data'].get('title',stem)
            if len(vids)!=1:c['error']='Missing video' if not vids else 'Multiple matching videos'
        except Exception as e:c['error']=str(e)
        result.append(c)
    return result
