"""Direct Windows.Gaming.Input route. Preferred four-motor path."""
import threading
_local = threading.local()


def apartment():
    if not getattr(_local, 'ready', False):
        from winrt.runtime import init_apartment, ApartmentType
        try:
            init_apartment(ApartmentType.MULTI_THREADED)
        except OSError as e:
            if getattr(e, 'winerror', None) not in (0x80010106, -2147417850) and getattr(e, 'hresult', None) not in (0x80010106, -2147417850):
                raise
        _local.ready = True


def devices():
    apartment()
    from winrt.windows.gaming.input import Gamepad
    return list(Gamepad.gamepads)


def probe():
    try:
        return {'module': 'Direct WGI', 'count': len(devices()), 'status': 'Enumeration only; physical qualification required'}
    except Exception as e:
        return {'module': 'Direct WGI', 'status': str(e)}


class WGI:
    name = 'Direct Windows.Gaming.Input'
    channels = 4
    connection = 'Unknown (WGI does not establish transport)'

    def __init__(self, index=None):
        pads = devices()
        if index is None and len(pads) != 1:
            raise RuntimeError(f'WGI found {len(pads)} gamepads; connect exactly one')
        if index is not None and not 0 <= index < len(pads):
            raise RuntimeError('Selected WGI controller is disconnected')
        self.pad = pads[index if index is not None else 0]
        self.removed=False; self.token=None
        try:
            from winrt.windows.gaming.input import Gamepad
            self.token=Gamepad.add_gamepad_removed(self._removed)
        except Exception:pass
        self.identity=self._identity(self.pad)
        if len(pads)>1 and self.identity is None:
            self.close()
            raise RuntimeError('Cannot distinguish multiple WGI controllers safely')

    def _removed(self,*args):
        # Conservative: require rescan if the device set changes.
        self.removed=True

    @staticmethod
    def _identity(pad):
        try:
            from winrt.windows.gaming.input import RawGameController
            return RawGameController.from_game_controller(pad).non_roamable_id
        except Exception:return None

    def connected(self):
        try:
            pads=devices()
            if self.removed:return False
            if self.identity is not None:
                return sum(self._identity(p)==self.identity for p in pads)==1
            return len(pads)==1
        except Exception:
            return False

    def poll(self):
        return self.connected()

    def write(self, v):
        apartment()
        from winrt.windows.gaming.input import GamepadVibration
        self.pad.vibration = GamepadVibration(left_motor=v[2] / 100, right_motor=v[3] / 100, left_trigger=v[0] / 100, right_trigger=v[1] / 100)

    def read(self):
        apartment()
        r = self.pad.get_current_reading()
        b = int(getattr(r.buttons,"value",r.buttons))
        return {
            'lt': int(max(0, min(255, round(r.left_trigger * 255)))),
            'rt': int(max(0, min(255, round(r.right_trigger * 255)))),
            'lx': float(r.left_thumbstick_x),
            'ly': float(r.left_thumbstick_y),
            'rx': float(r.right_thumbstick_x),
            'ry': float(r.right_thumbstick_y),
            # Official WGI GamepadButtons bit flags; independent of projected enum spelling.
            'buttons': {name:bool(b & mask) for name,mask in (
                ('start',1),('back',2),('a',4),('b',8),('x',16),('y',32),
                ('dpad_up',64),('dpad_down',128),('dpad_left',256),('dpad_right',512),
                ('lb',1024),('rb',2048),('ls',4096),('rs',8192))},
        }

    def activity(self):
        r = self.pad.get_current_reading()
        return bool(r.buttons or r.left_trigger > .12 or r.right_trigger > .12 or max(abs(r.left_thumbstick_x), abs(r.left_thumbstick_y), abs(r.right_thumbstick_x), abs(r.right_thumbstick_y)) > .3)

    def close(self):
        try:self.write((0, 0, 0, 0))
        finally:
            if self.token is not None:
                try:
                    from winrt.windows.gaming.input import Gamepad
                    Gamepad.remove_gamepad_removed(self.token)
                except Exception:pass
                self.token=None
