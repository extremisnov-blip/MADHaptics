"""Game-independent controller service. One writer, finite HID lease, explicit qualification."""
import ctypes as C, logging, os, threading, time, json
from pathlib import Path
from timeline import ZERO
from minput import label as device_label, identities, open_lab


def project_output(v, channels, mixed=False):
    from minput import project
    return project(v, channels, mixed)


log = logging.getLogger('controller')


def packet(v):
    v = tuple(round(max(0, min(100, x))) for x in v)
    return bytes([3, 15, *v, 6 if any(v) else 0, 0, 0])


class Pad(C.Structure):
    _fields_ = [
        ('buttons', C.c_ushort),
        ('lt', C.c_ubyte),
        ('rt', C.c_ubyte),
        ('lx', C.c_short),
        ('ly', C.c_short),
        ('rx', C.c_short),
        ('ry', C.c_short),
    ]


class State(C.Structure):
    _fields_ = [('packet', C.c_uint32), ('pad', Pad)]


class Vibration(C.Structure):
    _fields_ = [('left', C.c_ushort), ('right', C.c_ushort)]


class XInput:
    name = 'XInput'
    channels = 2
    connection = 'Unknown (XInput does not identify transport)'

    def __init__(self):
        for name in ('xinput1_4.dll', 'xinput1_3.dll', 'xinput9_1_0.dll'):
            try:
                self.dll = C.WinDLL(name, winmode=0x800)
                self.dll_name = name
                break
            except OSError:
                pass
        else:
            raise RuntimeError('XInput unavailable')
        self.get = self.dll.XInputGetState
        self.get.argtypes = [C.c_uint32, C.POINTER(State)]
        self.get.restype = C.c_uint32
        self.set = self.dll.XInputSetState
        self.set.argtypes = [C.c_uint32, C.POINTER(Vibration)]
        self.set.restype = C.c_uint32
        self.slot = None

    def state(self, i):
        s = State()
        return s if self.get(i, C.byref(s)) == 0 else None

    def slots(self):
        return [i for i in range(4) if self.state(i) is not None]

    def connected(self):
        return self.slot is not None and self.slot in self.slots()

    def read(self):
        if self.slot is None:
            return None
        s = self.state(self.slot)
        if not s:
            return None
        b = s.pad.buttons
        return {
            'lt': int(s.pad.lt),
            'rt': int(s.pad.rt),
            'lx': max(-1.0, min(1.0, s.pad.lx / 32767.0)),
            'ly': max(-1.0, min(1.0, s.pad.ly / 32767.0)),
            'rx': max(-1.0, min(1.0, s.pad.rx / 32767.0)),
            'ry': max(-1.0, min(1.0, s.pad.ry / 32767.0)),
            'buttons': {
                'dpad_up': bool(b & 0x0001), 'dpad_down': bool(b & 0x0002), 'dpad_left': bool(b & 0x0004), 'dpad_right': bool(b & 0x0008),
                'start': bool(b & 0x0010), 'back': bool(b & 0x0020), 'ls': bool(b & 0x0040), 'rs': bool(b & 0x0080),
                'lb': bool(b & 0x0100), 'rb': bool(b & 0x0200), 'a': bool(b & 0x1000), 'b': bool(b & 0x2000), 'x': bool(b & 0x4000), 'y': bool(b & 0x8000),
            },
        }

    def write(self, v):
        if self.slot is None:
            raise RuntimeError('No XInput slot')
        r = self.set(self.slot, C.byref(Vibration(round(v[2] * 655.35), round(v[3] * 655.35))))
        if r:
            raise OSError(f'XInputSetState error {r}')

    def close(self):
        pass


class Bluetooth:
    name = 'Direct Bluetooth HID'
    channels = 4
    connection = 'Bluetooth'

    def __init__(self, hid, info):
        self.hid = hid
        self.dev = hid.device()
        self.dev.open_path(info['path'])
        self.info = info

    def connected(self):
        return any(d.get("path")==self.info.get("path") for d in self.hid.enumerate())

    def read(self):
        return None

    def write(self, v):
        b = packet(v)
        n = self.dev.write(b)
        if n != len(b):
            raise OSError(f'HID short write: {n}/{len(b)}')

    def close(self):
        self.dev.close()


def inventory(root):
    """No vibration. Log USB/BT where enumerator reports bus; receiver never inferred."""
    rows = []
    candidates = []
    xi = None
    if os.name != 'nt':
        return rows, candidates, xi
    for dll in ('GameInput.dll', 'GameInputRedist.dll', 'Windows.Gaming.Input.dll'):
        try:
            C.WinDLL(dll, winmode=0x800)
            rows.append({'module': dll, 'status': 'DLL loadable; direct API not implemented'})
        except OSError:
            rows.append({'module': dll, 'status': 'DLL not loadable; not a capability test'})
    try:
        import hid
        devices = hid.enumerate()
        for d in devices:
            if d.get('usage_page') != 1 or d.get('usage') not in (4, 5):
                continue
            b = d.get('bus_type')
            v = d.get('vendor_id')
            p = d.get('product_id')
            row = {'module': 'HID', 'vendor_id': v, 'product_id': p, 'product': d.get('product_string'), 'release_number': d.get('release_number'), 'bus': b, 'connection': {1: 'USB', 2: 'Bluetooth', 3: 'I2C', 4: 'SPI'}.get(b, 'Unknown')}
            rows.append(row)
            if v == 0x045E and p == 0x0B13 and b == 2:
                candidates.append((hid, d))
    except Exception as e:
        rows.append({'module': 'HID', 'status': 'error', 'error': str(e)})
    try:
        xi = XInput()
        slots = xi.slots()
        rows.append({'module': 'XInput', 'dll': xi.dll_name, 'slots': slots, 'connection': 'Unknown'})
    except Exception as e:
        rows.append({'module': 'XInput', 'error': str(e)})
    from wgi_route import probe as wgi_probe
    rows.append(wgi_probe())
    from sdl_route import MODES
    rows.extend({'module':'SDL3 / '+m,'status':'DLL present; select route to test' if (root/'SDL3.dll').is_file() else 'Optional SDL3.dll not installed'} for m in MODES)
    return rows, candidates, xi


class Service:
    def __init__(self, root):
        self.root = Path(root)
        try:self.layout_override=json.loads((self.root/'Config'/'controller_config.json').read_text(encoding='utf8')).get('layout')
        except (OSError,ValueError,AttributeError):self.layout_override=None
        self.lock = threading.RLock()
        self.backend = None
        self.xi = None
        self.rows = []
        self.device_label = "Controller not scanned"
        self.status = 'Not scanned'
        self.qualified = False
        self.enabled = False
        self.command = ZERO
        self.forces=self.last_forces=None
        self.deadline = 0.0
        self.test_until = 0.0
        self.running = True
        self.last = None
        self.last_write = 0.0
        self.write_count = 0
        self.errors = 0
        self.scan_generation = 0
        self.selected_route = None
        self.trace = None
        self.last_nonzero = False
        self.max_write_ms = 0
        self.nonzero_writes = 0
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _write(self, v, force=False):
        if not self.backend:
            return False
        now = time.monotonic()
        effects=getattr(self,"forces",None) if not force and now<self.deadline else None
        if not force and effects==getattr(self,"last_forces",None) and v == self.last and (not any(v) or now - self.last_write < 0.025):
            return True
        try:
            prior = self.last
            t = time.monotonic()
            if effects is not None and getattr(self.backend,'kind',None)=='sense':
                from experimental_output import sony_report,trigger
                self.backend.send(sony_report('sense',v,tuple(trigger(abs(x),x<0) for x in effects)))
            else:self.backend.write(v)
            self.last_forces=effects
            self.write_count += 1
            self.last = v
            self.last_write = now
            elapsed = (time.monotonic() - t) * 1000
            self.max_write_ms = max(self.max_write_ms, elapsed)
            self.nonzero_writes += int(any(v))
            if self.trace and (v != prior or force or elapsed > 30):
                self.trace('motor_write', levels=list(v), write_ms=round(elapsed, 3), forced=force, backend=self.backend.name)
            self.last_nonzero = bool(any(v))
            if time.monotonic() - t > 0.03:
                log.warning('Slow output write %.1fms', 1000 * (time.monotonic() - t))
            return True
        except Exception:
            log.exception('Controller write failed')
            self.errors += 1
            self.status = 'Output failed; rescan'
            self.enabled = self.qualified = False
            try:
                self.backend.write(ZERO)
            except Exception:
                pass
            try:
                self.backend.close()
            except Exception:
                pass
            self.backend = None
            self.command = ZERO
            self.forces=None
            self.deadline = 0
            self.test_until = 0
            return False

    def stop(self):
        with self.lock:
            self.command = ZERO
            self.forces=None
            self.deadline = 0
            self.test_until = 0
            self._write(ZERO, True)

    def scan(self, route='auto'):
        with self.lock:
            self.stop()
            self.enabled = False
            self.qualified = False
            if self.backend:
                try:
                    self.backend.close()
                except Exception:
                    log.exception('Controller close failed')
                self.backend = None
            self.rows, candidates, self.xi = inventory(self.root)
            self.device_label=device_label(self.rows)
            log.info("MInput identities %s",identities(self.rows))
            log.info('Controller inventory %s', self.rows)
            self.status = 'No supported output route detected'
            self.last = None
            try:
                if route.startswith('exp:'):
                    from experimental_output import open_route
                    self.backend=open_route(dict(experimental=route[4:],translate=True,adaptive=False,shifts=False,pads=True))
                if route=='minput':
                    from wgi_route import WGI
                    from sdl_route import SDLRoute
                    dll=self.root/'SDL3.dll'
                    from experimental_output import SONY,open_route
                    direct={key for key,ids in SONY.items() for row in self.rows
                            if row.get('vendor_id')==0x054c and row.get('product_id') in ids and row.get('bus')==1}
                    if len(direct)==1 and not (self.xi and self.xi.slots()) and len(identities(self.rows))==1:
                        self.backend=open_route(dict(experimental=direct.pop(),translate=True,adaptive=False,shifts=False))
                    else:
                        self.backend=open_lab(self.rows,self.xi,WGI,sdl_factory=(lambda:SDLRoute(dll,'hidapi')) if dll.is_file() else None)
                if route.startswith('wgi:'):
                    from wgi_route import WGI
                    self.backend=WGI(int(route.split(':',1)[1]))
                if route in ('wgi','auto'):
                    from wgi_route import WGI
                    try:self.backend = WGI()
                    except Exception as e:
                        if route=='wgi':raise
                        log.info('WGI not ready; trying fallback: %s',e)
                if self.backend:pass
                elif route in ('x1nput','x1nput-usb','x1nput-bluetooth'):
                    from x1nput_route import open_selected
                    self.backend=open_selected({'x1nput':'auto','x1nput-usb':'usb','x1nput-bluetooth':'bluetooth'}[route])
                    self.rows.append({'module':self.backend.name,**self.backend.details})
                    log.info('Unified Xbox route %s',self.backend.details)
                elif route.startswith('sdl:'):
                    from sdl_route import SDLRoute
                    dll = self.root / 'SDL3.dll'
                    if not dll.is_file():
                        raise RuntimeError('Optional official SDL3.dll not present')
                    self.backend = SDLRoute(dll, route.split(':', 1)[1])
                elif route in ('auto', 'hid') and len(candidates) == 1:
                    self.backend = Bluetooth(*candidates[0])
                elif route.startswith('xinput:') and self.xi:
                    slot=int(route.split(':',1)[1])
                    if slot not in self.xi.slots():raise RuntimeError('Selected XInput slot is disconnected')
                    self.xi.slot=slot
                    self.backend=self.xi
                elif route in ('auto', 'xinput') and not (route == 'auto' and len(candidates) > 1) and self.xi and len(self.xi.slots()) == 1:
                    self.xi.slot = self.xi.slots()[0]
                    self.backend = self.xi
                if self.backend:
                    self.status = self.backend.name+' · '+getattr(self.backend,'connection','Windows')
                    self._write(ZERO, True)
                elif len(candidates) > 1 or (self.xi and len(self.xi.slots()) > 1):
                    self.status = 'Multiple controllers: connect one for qualification'
            except Exception as e:
                self.status = 'Open failed: ' + str(e)
                if self.backend:
                    try:self.backend.close()
                    except Exception:pass
                    self.backend=None
                if route.startswith('exp:'):log.info(self.status)
                elif not candidates and (not self.xi or not self.xi.slots()) and not any(row.get('count',0) for row in self.rows):
                    self.status='Waiting for controller';log.info(self.status)
                elif 'exactly one' in str(e) or 'Multiple' in str(e):log.info(self.status)
                else:log.exception('Open failed')
            self.selected_route = route
            self.scan_generation += 1
            log.info('Scan result %s', self.status)
            return self.status

    def activity_only(self):
        with self.lock:
            return self.input_activity()

    def input_activity(self):
        with self.lock:
            if self.backend and hasattr(self.backend, 'poll'):
                self.backend.poll()
            if self.backend and hasattr(self.backend, 'activity'):
                try:
                    return self.backend.activity()
                except Exception:
                    log.exception('Input activity failed')
                    return False
            if not self.xi:
                return False
            for i in self.xi.slots():
                s = self.xi.state(i)
                if s and (s.pad.buttons or s.pad.lt > 30 or s.pad.rt > 30 or max(abs(s.pad.lx), abs(s.pad.ly), abs(s.pad.rx), abs(s.pad.ry)) > 10000):
                    return True
            return False

    def read_input(self):
        with self.lock:
            if self.backend and hasattr(self.backend, 'read'):
                try:
                    state=self.backend.read()
                    if state is not None:return state
                    if (self.backend.name in ('Direct Bluetooth HID','X1nput-inspired Win32 USB','X1nput-inspired Win32 Bluetooth','Direct Bluetooth HID fallback') or self.backend.name.startswith('SDL3 / ')) and self.xi:
                        slots=self.xi.slots()
                        if len(slots)==1:
                            self.xi.slot=slots[0];return self.xi.read()
                except Exception:
                    log.exception('Controller read failed')
                    return None
            return None

    def healthcheck(self):
        with self.lock:
            if not self.backend:
                return False
            try:
                if hasattr(self.backend, 'poll') and not hasattr(self.backend,'connected'):
                    self.backend.poll()
                if self.selected_route in ('x1nput','minput') and hasattr(self.backend,'hid') and hasattr(self.backend,'path') and self.backend.name.startswith('X1nput-inspired'):
                    from x1nput_route import candidates
                    pads=candidates(self.backend.hid.enumerate())
                    route_ok=len(pads)==1 and pads[0]['path']==self.backend.path
                else:route_ok=not hasattr(self.backend,'connected') or self.backend.connected()
                if self.selected_route=='minput' and self.xi and len(self.xi.slots())>1:route_ok=False
                if not route_ok:
                    name = self.backend.name
                    try:
                        self.backend.close()
                    except Exception:
                        pass
                    self.backend = None
                    self.enabled = self.qualified = False
                    self.status = f'{name} disconnected — reconnect or rescan'
                    self.command = ZERO
                    self.deadline = 0.0
                    self.test_until = 0.0
                    if self.trace:
                        self.trace('controller_disconnected', backend=name)
                    log.warning('Controller disconnected: %s', name)
                    return False
            except Exception:
                log.exception('Controller healthcheck failed')
                self.enabled = self.qualified = False
                self.command=ZERO; self.deadline=0; self.test_until=0
                self._write(ZERO,True)
                if self.backend:
                    try:self.backend.close()
                    except Exception:pass
                    self.backend=None
                self.status = 'Controller healthcheck failed'
                if self.trace:self.trace('controller_health_failed')
                return False
            return True

    def submit(self, v, forces=None):
        with self.lock:
            if self.enabled and self.backend and not self.test_until:
                self.forces=forces
                self.command = tuple(round(max(0, min(100, x))) for x in v)
                self.deadline = time.monotonic() + 0.12

    def pulse(self, v, seconds=0.45):
        with self.lock:
            self.stop()
            if not self.backend:
                return False
            self.command = tuple(v)
            self.test_until = time.monotonic() + min(2.0, max(0.1, seconds))
            self.deadline = self.test_until
            return self._write(self.command, True)

    def _loop(self):
        while self.running:
            with self.lock:
                now = time.monotonic()
                if self.test_until and now >= self.test_until:
                    self.test_until = 0
                    self.command = ZERO
                self._write(self.command if now < self.deadline else ZERO)
            time.sleep(0.008)

    def close(self):
        self.running = False
        self.thread.join(timeout=1)
        with self.lock:
            self.stop()
            if self.backend:
                try:
                    self.backend.close()
                except Exception:
                    log.exception('Controller close failed')
                self.backend = None
            log.info('Output summary writes=%s nonzero=%s errors=%s max_write_ms=%.3f', self.write_count, self.nonzero_writes, self.errors, self.max_write_ms)
