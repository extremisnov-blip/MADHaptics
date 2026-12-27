"""External Xbox output (USB plus Bluetooth), inspired by X1nput's Win32 WriteFile route.
Not the upstream hook, and no claim that the enumerated HID handle is identical to XInput's.
Four independent HF-MDK percentages in LT, RT, LM, RM order. No input interception.
"""
import ctypes as C
from ctypes import wintypes as W
import os
ZERO=(0,0,0,0)
# Limit to the single wired Xbox identifier observed in the user's Mad Lab logs,
# plus the ordinary Series wired ID. No generic HID devices or receiver guessing.
PIDS={0x02ff,0x0b12}

def candidates(devices, transport='auto'):
    """Only the tested Series IDs; never guess an adapter or unrelated pad."""
    matches={}
    for d in devices:
        b=d.get('bus_type'); pid=d.get('product_id'); path=d.get('path')
        if d.get('vendor_id')!=0x045e or d.get('usage_page')!=1 or d.get('usage') not in (4,5) or not path:continue
        if (b==1 and pid in PIDS and transport in ('auto','usb')) or (b==2 and pid==0x0b13 and transport in ('auto','bluetooth')):
            matches[path]=d
    return list(matches.values())

def packet(v, bus=1):
    if len(v)!=4:raise ValueError('Expected exactly four motor values')
    # Preserve the tested USB encoding; keep HF-MDK's finite lease,
    # not upstream's long/repeating pulse. Wired lease behavior is unverified.
    if bus not in (1,2):raise ValueError('Unsupported transport')
    # Preserve the physically tested USB encoding. Standard Bluetooth HID magnitudes are 0..100.
    p=[round(max(0,min(100,float(x)))*255/100) if bus==1 else round(max(0,min(100,float(x)))) for x in v]
    return bytes((3,15,*p,6 if any(p) else 0,0,0))

class OVERLAPPED(C.Structure):
    _fields_=[('Internal',C.c_size_t),('InternalHigh',C.c_size_t),('Offset',W.DWORD),('OffsetHigh',W.DWORD),('hEvent',W.HANDLE)]

class X1Route:
    name='X1nput-inspired Win32 USB';channels=4;connection='USB (HID inventory)'
    def __init__(self, transport='auto', info=None, legacy=False):
        if os.name!='nt':raise RuntimeError('Windows only')
        import hid
        self.hid=hid; pads=candidates(hid.enumerate(),transport) if info is None else candidates([info],transport)
        if len(pads)!=1:raise RuntimeError(f'X1nput trial requires one matching Xbox HID interface; found {len(pads)}. Disconnect other controllers.')
        self.info=pads[0];self.path=self.info['path'];self.handle=None;self.dev=None
        self.bus=self.info['bus_type'];self.connection='USB (HID inventory)' if self.bus==1 else 'Bluetooth (HID inventory)'
        self.name='X1nput-inspired Win32 USB' if self.bus==1 else ('Direct Bluetooth HID fallback' if legacy else 'X1nput-inspired Win32 Bluetooth')
        if legacy and self.bus!=2:raise RuntimeError('Legacy fallback is Bluetooth only')
        self.details={'vendor_id':self.info['vendor_id'],'product_id':self.info['product_id'],'bus':self.bus,'method':'hidapi write, verified Bluetooth 9-byte report' if legacy else 'CreateFileW/WriteFile, exact 9-byte report','encoding_max':255 if self.bus==1 else 100,'experimental':True}
        if legacy:
            # Reuse the verified Bluetooth transport inside the unified module.
            self.dev=hid.device()
            try:self.dev.open_path(self.path)
            except Exception:
                self.dev.close();self.dev=None;raise
            return
        self.k=C.WinDLL('kernel32',use_last_error=True)
        specs={'CreateFileW':([W.LPCWSTR,W.DWORD,W.DWORD,C.c_void_p,W.DWORD,W.DWORD,W.HANDLE],W.HANDLE),'CreateEventW':([C.c_void_p,W.BOOL,W.BOOL,W.LPCWSTR],W.HANDLE),'WriteFile':([W.HANDLE,C.c_void_p,W.DWORD,C.POINTER(W.DWORD),C.POINTER(OVERLAPPED)],W.BOOL),'GetOverlappedResult':([W.HANDLE,C.POINTER(OVERLAPPED),C.POINTER(W.DWORD),W.BOOL],W.BOOL),'WaitForSingleObject':([W.HANDLE,W.DWORD],W.DWORD),'CancelIoEx':([W.HANDLE,C.POINTER(OVERLAPPED)],W.BOOL),'CloseHandle':([W.HANDLE],W.BOOL)}
        for name,(args,res) in specs.items():
            fn=getattr(self.k,name);fn.argtypes=args;fn.restype=res
        path=os.fsdecode(self.path)
        self.handle=self.k.CreateFileW(path,0x40000000,3,None,3,0x40000000,None)
        if self.handle in (None,C.c_void_p(-1).value):
            self.handle=None;raise C.WinError(C.get_last_error())
    def write(self,v):
        if self.dev is not None:
            payload=packet(v,2)
            if self.dev.write(payload)!=len(payload):raise IOError('Bluetooth short write')
            return
        if not self.handle:raise RuntimeError('Direct output route closed')
        payload=packet(v,self.bus);buf=C.create_string_buffer(payload,len(payload));n=W.DWORD();ov=OVERLAPPED()
        ev=self.k.CreateEventW(None,True,False,None)
        if not ev:raise C.WinError(C.get_last_error())
        ov.hEvent=ev
        try:
            ok=self.k.WriteFile(self.handle,buf,len(payload),C.byref(n),C.byref(ov))
            if not ok:
                err=C.get_last_error()
                if err!=997:raise C.WinError(err)
                result=self.k.WaitForSingleObject(ev,100)
                if result!=0:
                    self.k.CancelIoEx(self.handle,C.byref(ov))
                    # Drain cancellation before freeing the native buffer.
                    self.k.GetOverlappedResult(self.handle,C.byref(ov),C.byref(n),True)
                    raise TimeoutError(f'Direct output timed out or wait failed ({result})')
                if not self.k.GetOverlappedResult(self.handle,C.byref(ov),C.byref(n),False):raise C.WinError(C.get_last_error())
            if n.value!=len(payload):raise IOError(f'Direct short write {n.value}/{len(payload)}')
        finally:self.k.CloseHandle(ev)
    def connected(self):
        return bool(self.handle or self.dev is not None) and any(d.get('path')==self.path for d in candidates(self.hid.enumerate()))
    def read(self):return None
    def close(self):
        if self.dev is not None:
            d=self.dev
            try:self.write(ZERO)
            finally:self.dev=None;d.close()
        if self.handle:
            h=self.handle
            try:self.write(ZERO)
            finally:self.handle=None;self.k.CloseHandle(h)


def open_selected(transport='auto', info=None, factory=X1Route):
    if info is None:
        import hid
        pads=candidates(hid.enumerate(),transport)
        if len(pads)!=1:raise RuntimeError(f'Connect exactly one supported Xbox controller; found {len(pads)} matching interfaces')
        info=pads[0]
    try:
        route=factory(info=info)
        try:route.write(ZERO)
        except Exception:
            route.close()
            raise
        return route
    except Exception as error:
        if info['bus_type']!=2:raise
        route=factory(info=info,legacy=True)
        try:route.write(ZERO)
        except Exception:
            route.close();raise
        route.details['fallback_reason']=str(error)
        return route


class HotRoute:
    """Single writer with explicit neutral boundaries. Caller serializes operations.
    No cached nonzero command; no automatic choice between multiple interfaces.
    """
    channels=4
    def __init__(self, enumerate_devices=None, factory=None):
        if enumerate_devices is None:
            import hid
            enumerate_devices=hid.enumerate
        self.enumerate_devices=enumerate_devices
        self.factory=factory or (lambda d:open_selected(info=d))
        self.active=None;self.generation=0;self.events=[];self.reason='Waiting for one supported controller';self.last=ZERO
        self.maintain()
    @property
    def name(self):return self.active.name if self.active else 'X1nput unified / waiting'
    @property
    def details(self):return self.active.details if self.active else {'status':self.reason}
    def _event(self,why):
        self.generation+=1;self.events.append({'generation':self.generation,'backend':self.name,'reason':why,'details':self.details})
    def _drop(self,reason,still_present):
        if self.active is None:return
        old=self.active;self.active=None;self.last=ZERO;self.reason=reason
        try:old.close()
        except Exception:
            # If the old path still exists, a failed zero cannot safely be ignored.
            if still_present:raise
        self._event(reason)
    def maintain(self):
        pads=candidates(self.enumerate_devices());paths={d['path'] for d in pads}
        if self.active and (len(pads)!=1 or self.active.path not in paths):
            self._drop('Transport removed or ambiguous',self.active.path in paths)
        if self.active is not None:return
        if len(pads)!=1:
            self.reason=f'Waiting: {len(pads)} matching interfaces (connect exactly one)';return
        try:
            new=self.factory(pads[0])
            try:new.write(ZERO)
            except Exception:
                try:new.close()
                except Exception:pass
                raise
        except Exception as e:
            self.reason='Open failed: '+str(e);return
        self.active=new;self.last=ZERO;self.reason='Active';self._event('Opened neutral; fresh output only')
    def write(self,v):
        if self.active is None:return ZERO
        try:self.active.write(v)
        except Exception:
            if self.active.path in {d['path'] for d in candidates(self.enumerate_devices())}:raise
            self._drop('Transport lost during write',False);return ZERO
        self.last=tuple(v);return self.last
    def connected(self):return True # maintain() handles recovery; watchdog still applies
    def read(self):return None
    def close(self):
        if self.active:
            self._drop('Closed',True)
