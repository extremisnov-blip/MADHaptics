"""Optional SDL3 qualification paths. Requires user-supplied official matching SDL3.dll.
Hints request an input route; they do not prove which OS backend SDL selected.
"""
import ctypes as C,time,logging
log=logging.getLogger('sdl3')
MODES=('gameinput','wgi','hidapi')
class SDLRoute:
    connection='Unknown (SDL path hints do not establish transport)'
    def __init__(self,path,mode):
        if not path.is_file():raise RuntimeError("Optional official SDL3.dll missing; see MInput instructions")
        self.name='SDL3 / '+mode+' (requested)';self.dll=C.CDLL(str(path.resolve()));self.pad=None;self.initialized=False
        P,U,B,S=C.c_void_p,C.c_uint32,C.c_bool,C.c_char_p
        def api(name,ret,*args):
            fn=getattr(self.dll,'SDL_'+name);fn.restype=ret;fn.argtypes=list(args);return fn
        self.hint=api('SetHint',B,S,S);self.init=api('Init',B,U);self.quit=api('Quit',None);self.err=api('GetError',S);self.getpads=api('GetGamepads',C.POINTER(U),C.POINTER(C.c_int));self.free=api('free',None,P);self.openpad=api('OpenGamepad',P,U);self.closepad=api('CloseGamepad',None,P);self.padname=api('GetGamepadName',S,P);self.is_connected=api('GamepadConnected',B,P);self.props=api('GetGamepadProperties',U,P);self.prop=api('GetBooleanProperty',B,U,S,B);self.pump=api('PumpEvents',None);self.rumble=api('RumbleGamepad',B,P,C.c_uint16,C.c_uint16,U);self.triggers=api('RumbleGamepadTriggers',B,P,C.c_uint16,C.c_uint16,U)
        self.axis=api('GetGamepadAxis',C.c_int16,P,C.c_int)
        self.button=api('GetGamepadButton',B,P,C.c_int)
        self.hints={}
        flags={'SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS':1,'SDL_JOYSTICK_DIRECTINPUT':0,'SDL_XINPUT_ENABLED':0,'SDL_JOYSTICK_WGI':int(mode=='wgi'),'SDL_JOYSTICK_RAWINPUT':0,'SDL_JOYSTICK_HIDAPI':int(mode=='hidapi'),'SDL_JOYSTICK_GAMEINPUT':int(mode=='gameinput')}
        if mode=='hidapi':flags.update(SDL_JOYSTICK_HIDAPI_XBOX=1,SDL_JOYSTICK_HIDAPI_XBOX_ONE=1,SDL_JOYSTICK_HIDAPI_GIP=1)
        for k,v in flags.items():self.hints[k]=bool(self.hint(k.encode(),str(v).encode()))
        try:
            if not self.init(0x2000):raise RuntimeError('SDL_Init: '+self.error())
            self.initialized=True;ids=[];until=time.monotonic()+.5
            while time.monotonic()<until:
                self.pump();n=C.c_int();ptr=self.getpads(C.byref(n))
                if ptr:
                    try:ids=[ptr[i] for i in range(n.value)]
                    finally:self.free(ptr)
                if ids:break
                time.sleep(.05)
            self.count=len(ids)
            if len(ids)!=1:raise RuntimeError(f'SDL3 found {len(ids)} controllers; connect exactly one')
            self.instance=ids[0];self.pad=self.openpad(self.instance);
            if not self.pad:raise RuntimeError('SDL_OpenGamepad: '+self.error())
            self.model=(self.padname(self.pad) or b'Unknown').decode(errors='replace');p=self.props(self.pad);self.main=bool(self.prop(p,b'SDL.joystick.cap.rumble',False));self.impulse=bool(self.prop(p,b'SDL.joystick.cap.trigger_rumble',False));self.channels=4 if self.impulse else 2
            if not self.main:raise RuntimeError('SDL reports no main rumble capability')
        except BaseException:self.close();raise
    def error(self):return (self.err() or b'').decode(errors='replace')
    def write(self,v):
        from minput import project
        v=project(v,self.channels)
        ms=100 if any(v) else 0
        if not self.rumble(self.pad,round(v[2]*655.35),round(v[3]*655.35),ms):raise OSError('SDL main output: '+self.error())
        if self.impulse and not self.triggers(self.pad,round(v[0]*655.35),round(v[1]*655.35),ms):raise OSError('SDL trigger output: '+self.error())
        return v
    def connected(self):
        if not self.pad or not self.is_connected(self.pad):return False
        n=C.c_int();ptr=self.getpads(C.byref(n))
        if not ptr:return False
        try:return n.value==1 and ptr[0]==self.instance
        finally:self.free(ptr)
    def read(self):
        self.pump()
        x,y,u,v,l,r=[self.axis(self.pad,i)/32768 for i in range(6)]
        keys='a b x y back guide start ls rs lb rb dpad_up dpad_down dpad_left dpad_right'
        return dict(lx=x,ly=-y,rx=u,ry=-v,lt=round(255*max(0,l)),rt=round(255*max(0,r)),
                    buttons={n:self.button(self.pad,i) for i,n in enumerate(keys.split())})
    def poll(self):self.pump()
    def close(self):
        if self.pad:
            try:
                self.rumble(self.pad,0,0,0)
                if getattr(self,"impulse",False):self.triggers(self.pad,0,0,0)
            finally:self.closepad(self.pad);self.pad=None
        if self.initialized:self.quit();self.initialized=False

def probe(path):
    results=[]
    if not path.is_file():return [{'module':'SDL3 / '+m,'status':'Not available (official SDL3.dll not installed)'} for m in MODES]
    for m in MODES:
        r=None
        try:
            r=SDLRoute(path,m);results.append({'module':r.name,'model':r.model,'count':r.count,'api_channels':r.channels,'hints':r.hints,'status':'API capabilities only; physical test required'})
        except Exception as e:results.append({'module':'SDL3 / '+m,'status':str(e)})
        finally:
            if r:r.close()
    return results
