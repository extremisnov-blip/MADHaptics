"""Bounded movement-only trace; never feeds haptic decisions."""
import json,queue
from catalog import HERE
from collections import deque
CANDIDATES=json.loads((HERE/'movement_candidates.json').read_text())
class MovementTrace:
    def __init__(self,path,inputs):
        self.file=path.open('w',encoding='utf8',buffering=65536);self.inputs=inputs
        self.pre=deque(maxlen=2048);self.last={};self.until=0;self.written=set();self.seq=0
    def write(self,row):
        self.file.write(json.dumps(row,separators=(',',':'))+'\n')
    def poll(self):
        for _ in range(128):
            try:m=self.inputs.get_nowait()
            except queue.Empty:return
            stamp=m['utc_ms'];self.write(m);self.until=max(self.until,stamp+2200)
            for r in self.pre:
                if r['utc_ms']>=stamp-500 and r['trace_seq'] not in self.written:
                    self.write(r);self.written.add(r['trace_seq'])
    def observe(self,row):
        if row.get('type')!='animation_playback':return
        fp=row.get('clip_fingerprint'); candidate=CANDIDATES.get(fp,[])
        if row.get('owner')!='Max' and not candidate:return
        stamp=row.get('utc_ms');clock=row.get('clock_s');w=row.get('weight')
        if not isinstance(stamp,(int,float)) or not isinstance(clock,(int,float)) or not isinstance(w,(int,float)):return
        key=(row.get('owner'),row.get('control'),fp);prev=self.last.get(key)
        if prev and stamp-prev[0]<120 and clock>=prev[1]-.03 and abs(w-prev[2])<.2:return
        self.last[key]=(stamp,clock,w)
        if len(self.last)>8192:self.last={k:v for k,v in self.last.items() if stamp-v[0]<3000}
        self.seq+=1;r={**row,'trace_seq':self.seq,'archive_movement_candidates':candidate}
        self.pre.append(r)
        if candidate or stamp<=self.until:
            self.write(r);self.written.add(self.seq)
        if len(self.written)>4096:self.written.intersection_update(r['trace_seq'] for r in self.pre)
    def close(self):
        self.poll();self.file.close()
