"""Test21: snapshot-guided, bounded live animation discovery.
Candidate links are not proof of actor ownership. No game memory writes.
"""
import collections, math, struct, time
from playback import Playback, q, heap, pointers, CONTROLS, SKELS, CHAR_CONTROL, INSTANCE, STATE, MODEL, BIND

MAX_BYTES=5*1024*1024
MAX_READS=100000
MAX_NODES=4096
DEPTH=8
WALL=.035
# Observed in Snapshot02 at active Max Fireman and Fury Throw controls.
CHAIN=((144,'poseproducerimpl'),(112,'canimationrulesystem'),(64,'cstatemachineinstance'),(184,'cstate@'),(128,'canimatedskeleton'))

class Budget:
    def __init__(self,reader,wall=WALL):
        self.reader=reader;self.until=time.monotonic()+wall;self.calls=0;self.bytes=0;self.limit=''
    def available(self):
        if self.limit:return False
        if time.monotonic()>=self.until:self.limit='wall'
        elif self.calls>=MAX_READS:self.limit='calls'
        elif self.bytes>=MAX_BYTES:self.limit='bytes'
        return not self.limit
    def read(self,p,n):
        if not self.available() or n<=0:return b''
        if self.bytes+n>MAX_BYTES:self.limit='bytes';return b''
        self.bytes+=n;self.calls+=1;return self.reader.read(p,n)

def span(reader,p,n):
    out=bytearray()
    while len(out)<n and reader.available():
        at=p+len(out);size=min(n-len(out),4096-at%4096);v=reader.read(at,size);out.extend(v)
        if len(v)!=size:break
    return bytes(out)

def accepted(name):
    s=name.lower()
    return name in SKELS|CONTROLS|{CHAR_CONTROL,INSTANCE,STATE,MODEL} or any(x in s for x in ('poseproducerimpl','canimationrulesystem','cstate@','ctransitorystate@','skeletalanimatedobject','clocomotiongraph'))

def width(name,bounds):
    if name=='CCharacter':return min(16384,max(952,bounds.get(name,952)))
    if name==CHAR_CONTROL:return 4096
    if name in SKELS:return 2048
    if name in CONTROLS:return 64
    if 'boost' in name.lower():return 128 # includes observed candidate +112; not proof of object extent
    return min(8192,max(2048,bounds.get(name,0)))

class Discovery:
    def __init__(self,reader,base,build,bounds):
        self.reader=reader;self.base=base;self.build=build;self.bounds=bounds;self.last_stats={}
    def discover(self,actor,wall=WALL):
        budget=Budget(self.reader,wall);rt=Playback(budget,self.base,self.build,self.bounds)
        old=rt.typed;cache={}
        def typed(p):
            if p not in cache and budget.available():cache[p]=old(p)
            return cache.get(p,('',0))
        rt.typed=typed
        rigs={};direct={};todo=collections.deque();seen=set();root_links=[]
        def add(p,name,route,depth):
            if p in seen or not heap(p) or depth>DEPTH or len(seen)>=MAX_NODES:return
            seen.add(p)
            if name in SKELS:rigs[p]=route;return
            if name in CONTROLS:direct[p]=route;return
            todo.append((p,name,route,depth))
        def follow(p,off,expected):
            raw=q(budget.read(p+off,8));name,adj=typed(raw)
            return (raw-adj,name) if expected in name.lower() and heap(raw-adj) else (0,'')
        # Direct character link is tried before broad scanning; no hardcoded runtime addresses.
        if typed(actor)!=('CCharacter',0):return {},{},dict(limit='invalid actor',bytes=budget.bytes,calls=budget.calls)
        if self.bounds.get('CCharacter',0)>=7224:
            p,name=follow(actor,7216,'canimationcontrol@ncharactersystem')
            if p:root_links.append((p,name,[('ptr',7216)]))
        for p,name,route in root_links:
            add(p,name,route,1);at=p;trail=list(route)
            for off,expect in CHAIN:
                at,typ=follow(at,off,expect)
                if not at:break
                trail.append(('ptr',off));add(at,typ,list(trail),len(trail))
        # Full inferred actor range, then prioritize typed animation-only branches.
        def links(p,data):
            for off,v in pointers(data):
                if not budget.available():return
                if self.base<=v<self.base+self.build['size']:
                    hit=rt.types.get(v)
                    name,adj=hit if hit else (rt.normalize_rtti(rt.class_name(v)),0)
                    dest=p+off-adj;edge=('embed',off)
                else:
                    name,adj=typed(v);dest=v-adj;edge=('ptr',off)
                if accepted(name) and dest!=p:yield dest,name,edge
        for p,name,edge in links(actor,span(budget,actor,width('CCharacter',self.bounds))):add(p,name,[edge],1)
        while todo and budget.available():
            p,name,route,depth=todo.popleft();data=span(budget,p,width(name,self.bounds))
            for dest,t,edge in links(p,data):add(dest,t,route+[edge],depth+1)
            # Typed vector entries only; no traversal into other actors or arbitrary heap.
            for off,v in pointers(data):
                if not budget.available():break
                if off+16>len(data) or self.base<=v<self.base+self.build['size']:continue
                count,cap=struct.unpack_from('<II',data,off+8);cap&=0x3fffffff
                if not 1<=count<=256 or not count<=cap<=4096:continue
                arr=budget.read(v,count*8)
                if len(arr)!=count*8:continue
                for i,x in pointers(arr):
                    if not budget.available():break
                    t,adj=typed(x)
                    if accepted(t):add(x-adj,t,route+[('array',off,i//8)],depth+1)
        stats=dict(bytes=budget.bytes,calls=budget.calls,limit=budget.limit,nodes=len(seen),rigs=len(rigs),direct_controls=len(direct),unvisited=len(todo))
        self.last_stats=stats;return rigs,direct,stats
    def controls(self,rt,rig):
        """Additional slots, candidate only; fast narrow 128-byte header first.
        The captured active wrestling controls were at array offset 32.
        """
        if rt.typed(rig)[0] not in SKELS:return {}
        rows={}
        # Original controls ambiguity policy preserved in legacy path.
        data=rt.reader.read(rig,128)
        for off in range(8,min(112,len(data)-16)+1,8):
            v=q(data,off);size,cap=struct.unpack_from('<II',data,off+8);cap&=0x3fffffff
            if not heap(v) or not 1<=size<=256 or not size<=cap<=4096:continue
            arr=rt.reader.read(v,size*8)
            if len(arr)!=size*8:continue
            for i,c in pointers(arr):
                sample=self.control(rt,c)
                if sample:rows[c]=(*sample,off,i//8)
        return rows
    @staticmethod
    def control(rt,c):
        if rt.typed(c)[0] not in CONTROLS:return None
        h=rt.reader.read(c,64)
        if len(h)!=64:return None
        clock,weight=struct.unpack_from('<ff',h,16);b=q(h,56)
        if heap(b) and math.isfinite(clock) and math.isfinite(weight) and 0<weight<=1.01 and clock>=0 and rt.typed(b)[0]==BIND:return b,clock,weight
        return None
