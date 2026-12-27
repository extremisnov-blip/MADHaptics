"""Read-only, rotating inventory of reachable animation groups.
Candidate windows are not allocation bounds or proof of ownership.
"""
from collections import deque
import math,struct,time
from playback import Playback, q, heap, pointers, SKELS, CONTROLS, BIND
from extended import accepted,width,CHAIN

class Groups:
    def __init__(self,reader,base,build,bounds,log):
        self.reader=reader;self.rt=Playback(reader,base,build,bounds);self.base=base;self.build=build;self.bounds=bounds;self.log=log
        self.root=None;self.todo=deque();self.nodes=set();self.rigs={};self.direct={};self.poll=deque();self.members={};self.last_groups={};self.last_cycle=0.;self.cycle=0;self.depth_skips=0;self.cap_skips=0
    def set_root(self,root):
        if root!=self.root:
            self.root=root;self.todo.clear();self.nodes.clear();self.rigs.clear();self.direct.clear();self.poll.clear();self.members.clear();self.last_groups.clear();self.last_cycle=0.
            self.log('group_root',actor=hex(root) if root else None)
    def add(self,p,name,route,depth):
        if not heap(p) or p in self.nodes:return
        if depth>12:self.depth_skips+=1;return
        if len(self.nodes)>=4096:self.cap_skips+=1;return
        self.nodes.add(p)
        if name in SKELS:
            self.rigs[p]=route
            if ('rig',p) not in self.poll:self.poll.append(('rig',p))
        elif name in CONTROLS:
            self.direct[p]=route
            if ('direct',p) not in self.poll:self.poll.append(('direct',p))
            return
        self.todo.append((p,name,route,depth))
    def read_window(self,p,n):
        # Read page-wise; never assume an inferred window is the allocation size.
        b=bytearray()
        while len(b)<n:
            at=p+len(b);want=min(n-len(b),4096-at%4096);v=self.reader.read(at,want);b.extend(v)
            if len(v)!=want:break
        return bytes(b)
    def scan_node(self,p,name,route,depth):
        if self.rt.typed(p)[0]!=name:return
        data=self.read_window(p,width(name,self.bounds));typed={}
        def resolve(a):
            if a not in typed:typed[a]=self.rt.typed(a)
            return typed[a]
        for off,v in pointers(data):
            if self.base<=v<self.base+self.build['size']:
                hit=self.rt.types.get(v);kind,adj=hit if hit else (self.rt.normalize_rtti(self.rt.class_name(v)),0)
                dest=p+off-adj;edge=('embed',off)
            else:
                kind,adj=resolve(v);dest=v-adj;edge=('ptr',off)
            if accepted(kind) and dest!=p:self.add(dest,kind,route+[edge],depth+1)
            if off+16>len(data) or self.base<=v<self.base+self.build['size']:continue
            count,capacity=struct.unpack_from('<II',data,off+8);capacity&=0x3fffffff
            if not 1<=count<=4096 or not count<=capacity<=65536:continue
            arr=self.reader.read(v,count*8)
            if len(arr)!=count*8:continue
            for i,a in pointers(arr):
                kind,adj=resolve(a)
                if accepted(kind):self.add(a-adj,kind,route+[('array',off,i//8)],depth+1)
    def discover_step(self,seconds=.018):
        now=time.monotonic()
        if not self.root:return
        if not self.todo and now-self.last_cycle>=1.5:
            self.last_cycle=now;self.cycle+=1;self.nodes.clear();self.depth_skips=self.cap_skips=0
            self.add(self.root,'CCharacter',[],0)
            # Prioritize the known Test21 path without excluding other branches.
            if self.bounds.get('CCharacter',0)>=7224:
                at=q(self.reader.read(self.root+7216,8));kind,adj=self.rt.typed(at);at-=adj
                if 'canimationcontrol@ncharactersystem' in kind.lower():
                    route=[('ptr',7216)];self.add(at,kind,route,1)
                    for off,expected in CHAIN:
                        raw=q(self.reader.read(at+off,8));kind,adj=self.rt.typed(raw)
                        if expected not in kind.lower():break
                        at=raw-adj;route=route+[('ptr',off)];self.add(at,kind,route,len(route))
        end=now+seconds
        while self.todo and time.monotonic()<end:
            self.scan_node(*self.todo.popleft())
        if not self.todo and self.last_cycle and getattr(self,'reported',0)!=self.cycle:
            self.reported=self.cycle;self.log('group_discovery',cycle=self.cycle,nodes=len(self.nodes),rigs={hex(k):v for k,v in self.rigs.items()},direct_count=len(self.direct),depth_skips=self.depth_skips,cap_skips=self.cap_skips)
    def control(self,p):
        if self.rt.typed(p)[0] not in CONTROLS:return None
        h=self.reader.read(p,64)
        if len(h)!=64:return None
        clock,weight=struct.unpack_from('<ff',h,16);b=q(h,56)
        if not (math.isfinite(clock) and math.isfinite(weight) and 0<=clock<120 and 0<weight<=1.01 and heap(b) and self.rt.typed(b)[0]==BIND):return None
        return b,clock,weight
    def arrays(self,rig):
        if self.rt.typed(rig)[0] not in SKELS:return {}
        data=self.read_window(rig,2048);groups={}
        for off in range(8,len(data)-15,8):
            vec=q(data,off);count,cap=struct.unpack_from('<II',data,off+8);cap&=0x3fffffff
            if not heap(vec) or not 1<=count<=4096 or not count<=cap<=65536:continue
            arr=self.reader.read(vec,count*8)
            if len(arr)!=count*8:continue
            rows=[];typed_count=0
            for i,c in pointers(arr):
                if self.rt.typed(c)[0] not in CONTROLS:continue
                typed_count+=1;v=self.control(c)
                if v:rows.append((c,*v,i//8))
            if typed_count:groups[off]=(vec,count,typed_count,rows)
        return groups
    def poll_step(self,seconds=.016):
        out=[];end=time.monotonic()+seconds
        # Round-robin: never repeatedly restart at group zero when a time slice ends.
        for _ in range(len(self.poll)):
            if time.monotonic()>=end:break
            kind,p=self.poll.popleft();self.poll.append((kind,p))
            if kind=='direct':
                v=self.control(p)
                if v:out.append((p,*v,'direct:'+hex(p),None))
                continue
            groups=self.arrays(p);current=set(groups)
            for off,(vec,count,typed_count,rows) in groups.items():
                key=(p,off);desc=(vec,count,typed_count)
                if self.last_groups.get(key)!=desc:
                    self.last_groups[key]=desc;self.log('control_group',group=f'{p:#x}+{off:#x}',array=hex(vec),slots=count,typed_controls=typed_count,route=self.rigs.get(p,[]))
                for c,b,clock,w,i in rows:
                    g=f'{p:#x}+{off:#x}';self.members.setdefault(c,{})[g]=time.monotonic();out.append((c,b,clock,w,g,i))
            for key in list(self.last_groups):
                if key[0]==p and key[1] not in current:
                    self.last_groups.pop(key);self.log('control_group_disappeared',group=f'{p:#x}+{key[1]:#x}')
        return out
    def memberships(self,c):
        now=time.monotonic();return sorted(g for g,t in self.members.get(c,{}).items() if now-t<1.5)
