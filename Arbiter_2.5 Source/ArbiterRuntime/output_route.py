"""Exclusive direct output selection and a best-effort zero watchdog.
No game logic; one active route at a time. Motor order LT, RT, L, R.
"""
import threading, time
ZERO=(0,0,0,0)

class HID:
    name='Direct Bluetooth HID'; channels=4
    def __init__(self):
        import hid
        pads=[d for d in hid.enumerate(0x045e,0x0b13) if d.get('usage_page')==1 and d.get('usage') in (4,5) and d.get('bus_type')==2]
        if len(pads)!=1:raise RuntimeError(f'HID: expected one verified Bluetooth Xbox Series controller, found {len(pads)}')
        self.dev=hid.device(); self.dev.open_path(pads[0]['path']); self.hid=hid; self.path=pads[0]['path']
    def write(self,v):
        report=bytes([3,15,*v,6 if any(v) else 0,0,0])
        if self.dev.write(report)!=len(report):raise IOError('Short HID write')
    def connected(self):
        return any(d.get('path')==self.path for d in self.hid.enumerate(0x045e,0x0b13))
    def close(self):self.dev.close()

def choose(preference='x1nput', hid_factory=HID, hot_factory=None, selected_factory=None):
    from x1nput_route import HotRoute, open_selected
    if preference.startswith('minput'):
        from minput import open_arbiter
        route,failures,identity,profiles=open_arbiter(preference)
        route.minput_identity=identity;route.minput_profiles=profiles
        return route,failures
    if preference not in ('auto','x1nput','x1nput-usb','x1nput-bluetooth','hid'):
        raise ValueError('Unknown hardware route')
    if preference=='hid':
        route=hid_factory()
        try:route.write(ZERO)
        except Exception:
            route.close();raise
        return route,[]
    if preference in ('auto','x1nput'):
        route=(hot_factory or HotRoute)()
        if route.active is None:
            raise RuntimeError(route.reason)
    else:
        route=(selected_factory or open_selected)('usb' if preference=='x1nput-usb' else 'bluetooth')
    details=route.details
    return route,[details['fallback_reason']] if 'fallback_reason' in details else []

class GuardedOutput:
    """Main loop writes only; watchdog may issue a serialized emergency zero.
    No hard-crash guarantee, and no preemption of a blocked driver API.
    """
    TTL=.18
    def __init__(self,route,clock=time.monotonic,start=True):
        self.route=route;self.clock=clock;self.lock=threading.RLock();self.stop_event=threading.Event()
        self.last=ZERO;self.deadline=0.;self.fault=None;self.input=None;self.input_error=None;self.thread=None;self.armed=False
        if start:
            self.thread=threading.Thread(target=self._monitor,daemon=True);self.thread.start()
    def refresh(self):
        with self.lock:
            if self.fault:raise RuntimeError(self.fault)
            self.deadline=self.clock()+self.TTL;self.armed=True
    def write(self,v):
        with self.lock:
            if self.fault:raise RuntimeError(self.fault)
            actual=self.route.write(tuple(v));self.last=tuple(v) if actual is None else tuple(actual);self.deadline=self.clock()+self.TTL;self.armed=True;return self.last
    def trip(self,reason):
        with self.lock:
            if self.fault:return
            self.fault=reason
            try:self.route.write(ZERO);self.last=ZERO
            except Exception as e:self.fault+='; emergency zero failed: '+str(e)
    def check_deadline(self):
        with self.lock:
            if self.armed and not self.fault and self.clock()>self.deadline:self.trip('Output watchdog expired')
    def _monitor(self):
        next_health=0.;next_input=0.;misses=0
        while not self.stop_event.wait(.025):
            self.check_deadline()
            if self.fault:return
            now=self.clock()
            try:
                if now>=next_health:
                    next_health=now+.25
                    if hasattr(self.route,'maintain'):
                        with self.lock:
                            if self.fault or self.stop_event.is_set():return
                            self.route.maintain();self.last=self.route.last
                        connected=True
                    else:connected=self.route.connected()
                    misses=0 if connected else misses+1
                    if getattr(self.route,'removed',False) or misses>=3:
                        self.trip('Controller disconnected or device set changed');return
                if now>=next_input and hasattr(self.route,'read'):
                    next_input=now+.035
                    try:
                        state=self.route.read();self.input=(self.clock(),state) if state is not None else None;self.input_error=None
                    except Exception as e:
                        self.input_error=str(e);next_input=now+1.0
            except Exception as e:self.trip('Controller monitor failed: '+str(e));return
    def close(self):
        self.stop_event.set()
        if self.thread:self.thread.join(1.)
        with self.lock:
            try:self.route.write(ZERO);self.last=ZERO
            finally:self.route.close()
