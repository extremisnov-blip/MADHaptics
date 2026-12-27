"""Read a MAD LAB recording and optional device tracks without extracting arbitrary archive paths."""
import sys,json,gzip,zipfile,tempfile
from pathlib import Path
from functools import lru_cache
import timeline
sys.path.append(str(Path(__file__).resolve().parent/'replay_core'))
import Replay,settings_panel as profile,lab_tracks
DEFAULT=profile.public(profile.BASE)
def contents(z,name,limit):
    if z.getinfo(name).file_size>limit:raise ValueError('Oversized '+name)
    return z.read(name)

@lru_cache(6)
def unpack(path,stamp,size):
    with zipfile.ZipFile(path) as z:
        info=json.loads(contents(z,'Set.json',2000000))
        if info['schema']!='madlab.set/1':raise ValueError('Unknown capture version')
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for name in ('metadata.json','source.jsonl.gz','Intended.haptics.json'):
                (root/name).write_bytes(contents(z,name,100000000))
            data=timeline.load(root/'Intended.haptics.json')
            pads=[];times=[]
            meta=json.loads((root/'metadata.json').read_bytes())
            parts,_,_=lab_tracks.segments(meta)
            with gzip.open(root/'source.jsonl.gz') as stream:
                for line in stream:
                    if stream.tell()>256000000:raise ValueError('Oversized recording')
                    row=json.loads(line);f=row['frame'];s=parts[row['segment']]
                    t=round(max(s['begin_ms'],s['origin_ms']+(f['t']-s['start'])*1000),3)
                    if t>=s['end_ms'] or times and t<=times[-1]:continue
                    pads.append(f['controller']);times.append(t)
            if times!=data['_times'][:-1]:raise ValueError('Input timestamps disagree with capture')
            data.update(pads=pads,archive=path,category=info['category'],stamp=(stamp,size))
            if 'devices.json' in z.namelist():
                extra=json.loads(contents(z,'devices.json',10000000))
                for key,low in [('dual',0),('force',-100)]:
                    rows=extra[key]
                    if len(rows)!=len(data['frames']) or any(len(r)!=2 or not all(timeline.number(x,low,100) for x in r) for r in rows):
                        raise ValueError('Invalid device track')
                data.update(extra)
            return data

def catalog(root):
    result=[]
    for path in sorted(root.rglob('*.madlab')):
        c=dict(path=path,title=path.stem,video=None,error=None,data=None)
        try:
            st=path.stat();data=unpack(path,st.st_mtime_ns,st.st_size)
            c.update(data=data,title=data['category'])
            matches=[v for v in path.parent.iterdir() if v.is_file() and v.suffix.lower() in timeline.MEDIA and v.stem.casefold()==path.stem.casefold()]
            if len(matches)!=1:raise ValueError('Missing video' if not matches else 'Multiple matching videos')
            c['video']=matches[0]
        except Exception as exc:c['error']=str(exc)
        result.append(c)
    return result or timeline.catalog(root)

@lru_cache(4)
def custom(path,stamp,settings,adapt=False):
    with tempfile.TemporaryDirectory() as folder,zipfile.ZipFile(path) as z:
        root=Path(folder)
        for name in ('metadata.json','source.jsonl.gz'):
            (root/name).write_bytes(contents(z,name,100000000))
        effects=[]
        lab_tracks.finish(root,json.loads(settings),adapt,effects)
        track=timeline.load(root/'Custom.haptics.json')
        track['adaptive']=effects+[(0,0)]
        return track

def replay(data,settings,adapt=False):
    track=custom(data['archive'],data['stamp'],json.dumps(settings,sort_keys=True),adapt)
    if track['_times']!=data['_times']:raise ValueError('Custom timeline drift')
    return track
