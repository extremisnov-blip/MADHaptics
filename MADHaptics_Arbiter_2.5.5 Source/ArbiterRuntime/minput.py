"""MInput 0.1: independent routing and identity layer. No PadForge code.
Motor order LT, RT, left body, right body. No invented raw reports.
"""
import ctypes as C
import os, sys
from pathlib import Path
from minput_catalog import ROWS
from x1nput_route import candidates, HotRoute, open_selected
ZERO=(0,0,0,0)
DB={(v,p):(name,family,source,region,confidence) for v,p,name,family,source,region,confidence in ROWS}

# its MADInput btw....so original
def identify(d):
    v,p=d.get('vendor_id'),d.get('product_id')
    if not isinstance(v,int) or not isinstance(p,int):return None
    key=f'{v:04X}:{p:04X}'
    rec=DB.get((v,p))
    name,family,source,region,confidence=rec or (d.get('product') or d.get('product_string') or 'Uncatalogued controller','unknown','live enumeration','unknown','reported name only')
    return dict(id=key,model=name,family=family,source=source,region=region,confidence=confidence,connection=d.get('connection') or {1:'USB',2:'Bluetooth'}.get(d.get('bus_type'),'Unknown'),recognized=rec is not None)

def identities(devices):
    result=[]
    for d in devices:
        if d.get('module')=='HID' or (d.get('usage_page')==1 and d.get('usage') in (4,5)):
            r=identify(d)
            if r and r not in result:result.append(r)
    return result

def label(devices):
    r=identities(devices)
    if not r:return 'No HID identity exposed'
    if len(r)!=1:return 'Multiple HID identities; see diagnostics'
    d=r[0];return f"{d['model']} [{d['id']}] · {d['connection']}"+('' if d['recognized'] else ' · uncatalogued')

def project(v,channels,mixed=False):
    v=tuple(round(max(0,min(100,x))) for x in v)
    if len(v)!=4:raise ValueError('Expected four channels')
    if channels==4:return v
    if mixed:return (0,0,round(v[2]+(100-v[2])*v[0]/100),round(v[3]+(100-v[3])*v[1]/100))
    return (0,0,v[2],v[3])

class _Pad(C.Structure):
    _fields_=[('buttons',C.c_ushort),('lt',C.c_ubyte),('rt',C.c_ubyte),('lx',C.c_short),('ly',C.c_short),('rx',C.c_short),('ry',C.c_short)]
class _State(C.Structure):
    _fields_=[('packet',C.c_uint32),('pad',_Pad)]
class _Vibration(C.Structure):
    _fields_=[('left',C.c_ushort),('right',C.c_ushort)]
class XInputRoute:
    name='MInput / XInput';channels=2;connection='Unknown (XInput)'
    def __init__(self,required_slot=None,probe_only=False):
        if os.name!='nt':raise RuntimeError('Windows only')
        for lib in ('xinput1_4.dll','xinput1_3.dll','xinput9_1_0.dll'):
            try:self.dll=C.WinDLL(lib,winmode=0x800);break
            except OSError:continue
        else:raise RuntimeError('XInput unavailable')
        self.get=self.dll.XInputGetState;self.get.argtypes=[C.c_uint32,C.POINTER(_State)];self.get.restype=C.c_uint32
        self.set=self.dll.XInputSetState;self.set.argtypes=[C.c_uint32,C.POINTER(_Vibration)];self.set.restype=C.c_uint32
        slots=self.slots()
        if len(slots)!=1 or (required_slot is not None and slots!=[required_slot]):raise RuntimeError(f'Connect one XInput controller'+(f' in slot {required_slot}' if required_slot is not None else '')+f'; found {slots}')
        self.slot=slots[0];self.closed=False;self.paths=self._paths();self.details={'slot':self.slot,'api_channels':2,'dll':lib,'background':'XInput; live test required'}
        if not probe_only:self.write(ZERO)
    def state(self,i):
        s=_State();return s if self.get(i,C.byref(s))==0 else None
    def slots(self):return [i for i in range(4) if self.state(i) is not None]
    @staticmethod
    def _paths():
        try:return frozenset(d.get('path') for d in enumerate_hid() if d.get('usage_page')==1 and d.get('usage') in (4,5) and d.get('path'))
        except Exception:return None
    def connected(self):
        if self.closed or self.slots()!=[self.slot]:return False
        paths=self._paths()
        return self.paths is None or paths==self.paths
    def read(self):
        s=self.state(self.slot)
        if s is None:return None
        p=s.pad;b=p.buttons
        return {'lt':int(p.lt),'rt':int(p.rt),'lx':max(-1,p.lx/32767),'ly':max(-1,p.ly/32767),'rx':max(-1,p.rx/32767),'ry':max(-1,p.ry/32767),'buttons':{n:bool(b&m) for n,m in [('a',0x1000),('b',0x2000),('x',0x4000),('y',0x8000),('lb',0x100),('rb',0x200),('ls',0x40),('rs',0x80),('start',0x10),('back',0x20),('dpad_up',1),('dpad_down',2),('dpad_left',4),('dpad_right',8)]}}
    def write(self,v):
        if self.closed:raise RuntimeError('Closed route')
        v=project(v,2);r=self.set(self.slot,C.byref(_Vibration(round(v[2]*655.35),round(v[3]*655.35))))
        if r:raise OSError(f'XInputSetState returned {r}')
        return v
    def close(self):
        if not self.closed:
            try:self.write(ZERO)
            finally:self.closed=True

def enumerate_hid():
    import hid
    return hid.enumerate()

def executable_root():return Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent

def open_arbiter(preference='minput',enumerator=enumerate_hid,hot_factory=HotRoute,xi_factory=XInputRoute,sdl_factory=None):
    # Native game hook currently owns only XInput slot 0. Never route to another slot.
    try:devices=enumerator()
    except Exception:devices=[]
    matches=candidates(devices);names=identities(devices)
    if len(matches)>1 or len(names)>1:raise RuntimeError('Multiple controller identities or direct interfaces; connect one controller')
    if preference=='minput-sdl':
        # SDL is explicitly experimental; require one game-compatible XInput slot before opening.
        check=xi_factory(required_slot=0,probe_only=True);check.closed=True
        if sdl_factory is None:
            from sdl_route import SDLRoute
            sdl_factory=lambda:SDLRoute(executable_root()/'SDL3.dll','hidapi')
        route=sdl_factory()
        try:route.write(ZERO)
        except Exception:
            route.close();raise
    elif preference=='minput' and matches:
        route=hot_factory()
        if route.active is None:raise RuntimeError(route.reason)
    elif preference in ('minput','minput-xinput'):
        route=xi_factory(required_slot=0)
    else:raise ValueError('Unknown MInput preference')
    # No nonzero trial or cross-protocol fallback on a failed open.
    return route,[],label(devices),names

def open_lab(devices,xi,wgi_factory,selected_factory=open_selected,sdl_factory=None):
    """Direct known Xbox first; WGI for non-360 candidates; XInput for 360-like IDs.
    Existing routes are retained, and no identity grants access to raw reports.
    """
    ids=identities(devices)
    known=[r for r in ids if r['family']=='Xbox direct']
    slots=xi.slots() if xi else []
    if len(slots)>1 or len(ids)>1:raise RuntimeError('Connect exactly one controller')
    if known:return selected_factory('auto')
    # 360-like controllers have a well-defined two-channel Windows route. Other
    # devices may expose more capabilities, so try the optional SDL HID backend
    # before WGI. A failed open is not proof that a motor is absent.
    plain=any(r['family'] in ('XInput 360','XInput') for r in ids)
    if plain and len(slots)==1:
        xi.slot=slots[0];return xi
    failures=[]
    if sdl_factory is not None:
        try:return sdl_factory()
        except Exception as e:failures.append('SDL HID: '+str(e))
    try:return wgi_factory()
    except Exception as e:failures.append('WGI: '+str(e))
    if len(slots)==1:
        xi.slot=slots[0];return xi
    raise RuntimeError('; '.join(failures) or 'No supported output route')
