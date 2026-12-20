"""Resolve animation controls using static vtables plus live MSVC RTTI."""
import math, struct
from catalog import signature,sample_offsets

SKELS={'CAnimatedSkeleton@NAnimationSystem','hkaAnimatedSkeleton'}
CONTROLS={'CDefaultAnimationControl@NAnimationSystem','hkaDefaultAnimationControl'}
INSTANCE='CAnimationInstanceImpl@NAnimationSystem'
STATE='CStateMachineInstance@NAnimationSystem'
CHAR_CONTROL='CAnimationControl@NCharacterSystem'
MODEL='CAnimatedModel'
BIND='hkaAnimationBinding'
SPLINE='hkaSplineCompressedAnimation'
INTERLEAVED='hkaInterleavedUncompressedAnimation'
INTERMEDIARIES={INSTANCE,STATE,CHAR_CONTROL,'CLocomotionGraph','CAnimationRuleSystem','CAgentOnFootController'}

def q(b,i=0): return struct.unpack_from('<Q',b,i)[0] if i+8<=len(b) else 0
def f(b,i): return struct.unpack_from('<f',b,i)[0]
def heap(p): return 65536<=p<=0x7ffffffffff0 and p%8==0
def pointers(b): return ((i,q(b,i)) for i in range(0,len(b)-7,8) if heap(q(b,i)))

class Playback:
    def __init__(self,reader,base,build,bounds=None):
        self.reader=reader;self.base=base;self.bounds=bounds or {}
        self.types={base+a:(name,adjust) for name,vs in build['types'].items() for a,adjust in vs}
        self.cache={};self.image_size=build['size'];self.class_names={};self.dynamic_types={}

    def class_name(self,vtable):
        if not self.base<vtable<self.base+self.image_size:return ''
        if vtable in self.class_names:return self.class_names[vtable]
        col=q(self.reader.read(vtable-8,8));name=''
        if self.base<col<self.base+self.image_size:
            raw=self.reader.read(col,24)
            if len(raw)==24:
                sig,_,_,desc,_,self_rva=struct.unpack('<6I',raw)
                if sig==1 and self.base+self_rva==col and desc+16<self.image_size:
                    text=self.reader.read(self.base+desc+16,144).split(b'\0',1)[0]
                    if text.startswith((b'.?AV',b'.?AU')):name=text.decode('ascii','replace')
        self.class_names[vtable]=name
        return name

    @staticmethod
    def normalize_rtti(raw):
        if raw.startswith('.?AV') or raw.startswith('.?AU'):raw=raw[4:]
        if raw.endswith('@@'):raw=raw[:-2]
        return raw

    def typed(self,p):
        if not heap(p):return '',0
        vt=q(self.reader.read(p,8))
        known=self.types.get(vt)
        if known:return known
        if vt not in self.dynamic_types:
            self.dynamic_types[vt]=self.normalize_rtti(self.class_name(vt))
        name=self.dynamic_types[vt]
        return (name,0) if name else ('',0)

    def targets(self,root,width):
        data=self.reader.read(root,width)
        for off,p in pointers(data):
            # Embedded polymorphic subobject: the field itself contains an image vtable.
            if self.base<=p<self.base+self.image_size:
                known=self.types.get(p)
                if known:
                    name,delta=known
                    yield name,root+off-delta,('embed',off)
                else:
                    name=self.normalize_rtti(self.class_name(p))
                    if name:yield name,root+off,('embed',off)
            else:
                name,delta=self.typed(p)
                if name:yield name,p-delta,('ptr',off)

    def roots(self,items):
        actors={}
        for addr,kind in items:
            p=int(addr,16);actual,delta=self.typed(p)
            if actual!=kind or delta:continue
            if kind=='CCharacter':actors[p]=[('GetPlayer',0)]
            if kind=='CPlayer':
                hits={a:edge for t,a,edge in self.targets(p,self.bounds.get('CPlayer',1128))
                      if t=='CCharacter' and self.typed(a)==('CCharacter',0)}
                if len(hits)==1:
                    a,edge=next(iter(hits.items()));actors[a]=[('CPlayer',0),edge]
        return actors

    def field_inventory(self,actor):
        out=[]
        for name,obj,edge in self.targets(actor,self.bounds.get('CCharacter',952)):
            out.append({'offset':edge[1],'type':name,'field':edge[0],
                        'object':hex(obj),'rtti':self.class_name(q(self.reader.read(obj,8)))})
        return out

    def _nested_rigs(self,obj,width,route,found,depth=0,embedded_owner=False):
        if depth>2:return
        for kind,p,edge in self.targets(obj,width):
            next_route=route+[edge]
            if kind in SKELS and self.typed(p)[0]==kind:
                found[p]=(next_route,embedded_owner or edge[0]=='embed')
            elif kind in INTERMEDIARIES:
                w=self.bounds.get(kind,256)
                if edge[0]=='embed':w=min(512,max(8,width-edge[1]))
                else:w=min(512,max(128,w))
                self._nested_rigs(p,w,next_route,found,depth+1,embedded_owner or edge[0]=='embed')

    def linked_model_rigs(self,actor):
        """Follow the directly embedded model and typed animation-state members.

        A model embedded inside CCharacter is owned by containment; it does not
        need a redundant pointer back to the same CCharacter. Pointer members
        are accepted as typed ownership routes and are still reported explicitly.
        """
        found={};actor_width=self.bounds.get('CCharacter',952)
        for kind,p,edge in self.targets(actor,actor_width):
            if kind==MODEL or kind in INTERMEDIARIES or kind in SKELS:
                if edge[0]=='embed':
                    width=min(512,max(8,actor_width-edge[1]))
                else:
                    width=min(512,max(128,self.bounds.get(kind,256)))
                if kind in SKELS and self.typed(p)[0]==kind:
                    found[p]=([edge],True)
                else:
                    self._nested_rigs(p,width,[edge],found,1,True)
        return found

    def owned_rigs(self,actor):
        found={};width=self.bounds.get('CCharacter',952)
        for kind,p,edge in self.targets(actor,width):
            if kind in SKELS and self.typed(p)[0]==kind:found[p]=[edge]
            elif kind in INTERMEDIARIES or kind==MODEL:
                if edge[0]=='embed':w=min(512,max(8,width-edge[1]))
                else:w=min(512,max(128,self.bounds.get(kind,256)))
                nested={};self._nested_rigs(p,w,[edge],nested,1,edge[0]=='embed')
                for rig,(route,strong) in nested.items():found[rig]=route
        return found

    def controls(self,skel):
        data=self.reader.read(skel,128)
        if self.typed(skel)[0] not in SKELS:return {}
        definitions=[off for off,p in pointers(data[:72]) if self.typed(p)[0]=='hkaSkeleton']
        if not definitions:return {}
        result={}
        for off in range(16,min(80,len(data)-16)+1,8):
            if not any(abs(off-at)<=32 for at in definitions):continue
            vec=q(data,off);size,cap=struct.unpack_from('<II',data,off+8)
            if not heap(vec) or not (0<size<=256 and size<=cap&0x3fffffff<=4096):continue
            arr=self.reader.read(vec,size*8)
            if len(arr)!=size*8:continue
            batch={}
            for i,p in enumerate(struct.unpack('<'+'Q'*size,arr)):
                if not heap(p):continue
                h=self.reader.read(p,64)
                if len(h)<64 or self.typed(p)[0] not in CONTROLS:continue
                clock,weight=struct.unpack_from('<ff',h,16);binding=q(h,56)
                if heap(binding) and math.isfinite(clock) and math.isfinite(weight):
                    batch[p]=(binding,clock,weight,off,i)
            if batch:
                if result and set(result)!=set(batch):return {}
                result.update(batch)
        return result

    def shadow_controls(self,skel):
        """Bounded diagnostic probe of alternate typed skeleton control arrays.

        No ownership or motor decision may be inferred from these candidates.
        Normal controls() remains unchanged, including its ambiguity rejection.
        """
        if self.typed(skel)[0] not in SKELS:return []
        data=self.reader.read(skel,128);rows=[]
        for off in range(8,min(112,len(data)-16)+1,8):
            vec=q(data,off);size,cap=struct.unpack_from('<II',data,off+8)
            if not heap(vec) or not (0<size<=64 and size<=(cap&0x3fffffff)<=4096):continue
            arr=self.reader.read(vec,size*8)
            if len(arr)!=size*8:continue
            for i,p in enumerate(struct.unpack('<'+'Q'*size,arr)):
                if len(rows)>=48:return rows
                if not heap(p) or self.typed(p)[0] not in CONTROLS:continue
                h=self.reader.read(p,64)
                if len(h)!=64:continue
                clock,weight=struct.unpack_from('<ff',h,16);binding=q(h,56)
                if heap(binding) and math.isfinite(clock) and math.isfinite(weight) and 0<weight<=1.01:
                    rows.append((p,binding,clock,weight,off,i))
        return rows

    def clip(self,binding):
        b=self.reader.read(binding,32)
        if len(b)!=32 or self.typed(binding)[0]!=BIND:return None
        clip=q(b,24);outer=clip;wrappers=[];visited=set()
        # Snapshot03b shows a typed underlying animation pointer at +56.
        # Validate every hop; unresolved wrappers remain visible in the capture.
        for _ in range(4):
            kind=self.typed(clip)[0]
            if kind!='hkaMirroredAnimation':break
            if clip in visited:return None
            visited.add(clip);wrappers.append(clip)
            child=q(self.reader.read(clip+56,8))
            if not heap(child) or self.typed(child)[0] not in (SPLINE,INTERLEAVED,'hkaMirroredAnimation'):return None
            clip=child
        kind=self.typed(clip)[0]
        if kind not in (SPLINE,INTERLEAVED):return None
        h=self.reader.read(clip,168)
        if len(h)!=168:return None
        label=('hkaMirroredAnimation -> ' if wrappers else '')+kind
        duration=f(h,20)
        if not math.isfinite(duration) or not 0<=duration<86400:return None
        if kind!=SPLINE:return ('',duration,outer,label)
        p=q(h,152);size=struct.unpack_from('<I',h,160)[0]
        try:offsets=sample_offsets(size)
        except ValueError:return None
        parts=[self.reader.read(p+i,16) for i in offsets]
        if any(len(x)!=16 for x in parts):return None
        key=(h[16:32],h[56:84],h[160:164],*parts)
        if key not in self.cache:
            if len(self.cache)>8192:self.cache.clear()
            self.cache[key]=signature(h,parts)
        return self.cache[key],duration,outer,label
