"""Optional output-only adapters. Nothing here enumerates hardware on import."""
import struct
import time

ZERO=(0,0,0,0)
OFF=bytes([5])+bytes(10)
SONY={'ds4':(0x05c4,0x09cc),'sense':(0x0ce6,0x0df2)}
VALVE={'steam_controller':(0x1302,)}
def percent(v):return min(100,max(0,round(v)))
def trigger(amount=0, resistance=False):
    """Ten zones. Leave initial travel free. Limit force to six of eight levels."""
    v=percent(amount)
    if not v:return OFF
    level=min(6,1+(v-1)*6//100)
    bits=sum((level-1)<<(3*i) for i in range(1,10))
    return struct.pack('<BHI2xBx',0x21 if resistance else 0x26,0x3fe,bits,0 if resistance else 28)

def sony_report(kind,v,effects=None):
    lt,rt,l,r=map(percent,v)
    motors=bytes((round(r*255/100),round(l*255/100)))
    if kind=='ds4':
        data=bytearray(32);data[:2]=bytes((5,1));data[4:6]=motors
    else:
        data=bytearray(48);data[:2]=bytes((2,15));data[3:5]=motors
        left,right=effects if effects is not None else (trigger(lt),trigger(rt))
        data[11:22]=right;data[22:33]=left
    return bytes(data)

def pulse(side,value):
    # Valve's legacy USB pulse command reverses the pad numbering.
    duration=60+round(percent(value)*2.6)
    return struct.pack('<BBBBHHHb',0,0x8f,8,side^1,duration,900,7,-6).ljust(65,b'\0')

class Driving:
    def __init__(self,opts):
        self.opts=opts
        self.reset()
    def reset(self):
        self.gear=None
        self.since=0
        self.shift=-100
    def frame(self,e,t,v,encode=trigger,off=OFF):
        impulses=tuple(encode(x) if self.opts['translate'] else off for x in v[:2])
        d=e.drive
        if not (e.position=='driver' and d.driving and e.cfg['vehicle_triggers']=='on'
                and e.cfg['impulses'] in ('all','vehicle') and e.envelope>.95 and not e.focused):
            self.reset()
            return impulses
        if self.opts['translate'] and 'ram' in getattr(d,'pulses',{}):
            start,_=d.pulses['ram']
            if 0<=t-start<.16 and any(v[:2]):return impulses
        if not self.opts['adaptive'] and not self.opts['shifts']:return impulses
        if (d.airborne or not d.input or not 0<=t-d.input[2]<.18 or
                not d.readings('gear',t,.55) or d.gear is None):
            self.reset()
            return impulses
        brake,gas,_=d.input
        gear=d.gear
        if gear!=self.gear:
            self.shift=t if self.gear and self.gear>0 and gear>0 else -100
            self.gear=gear
            self.since=t
        left,right=impulses
        tx=getattr(d,'drive_texture',None)
        boosting=getattr(tx,'boost_status','idle') in ('steady','recovering')
        if self.opts['adaptive']:
            modern=getattr(d,'live_mode',False)
            gain=d.trigger_gain if modern else 1
            pressure=getattr(e,'road_triggers',(0,0))
            if brake>=20:left=encode(min(90,(24+min(48,brake*.19))*gain),True)
            if gas>=20 and gear>0:
                load={1:12,2:26,3:40,4:54,5:72,6:85}.get(gear,32)
                if gear>=5:load-=42*min(1,max(0,t-self.since-1)/2)
                if modern:
                    load=min(86,12*gain+pressure[1]*1.8)
                if boosting:
                    boost_gain=2 if modern and getattr(d,'dev_mix',False) else gain
                    load=min(96,12*boost_gain+pressure[1]*2.6)
                elif 'boost' in d.pulses and 0<=t-d.pulses['boost'][0]<.45:load=min(96,90*gain)
                right=encode(load,True)
        if boosting:self.shift=-100
        if self.opts['shifts'] and not boosting and 0<=t-self.shift<.105:
            strength=(42,54,66,78,90)[min(5,gear)-1]
            if getattr(d,'calculated',False) and getattr(d,'live_mode',False) and gas>=20:
                from new_driving import shift_peak
                ordinary=strength*tx.pedal.scale
                target=tx.shift_target(gear,gas)
                strength=max(ordinary,78*target/34) if target>shift_peak(gear)*tx.pedal.scale else ordinary
            shift_gain=2 if getattr(d,'dev_mix',False) else getattr(d,'trigger_gain',1)
            kick=off if t-self.shift<.035 else encode(min(96,strength*(shift_gain if getattr(d,'live_mode',False) else 1)),True)
            if gas>=20:right=kick
            elif brake>=20:left=kick
        return left,right

WIRE_NOTICE='No DualSense USB connection detected. Connect by USB for all effects to work correctly.'

def needs_wire(kind,hid=None):
    if kind!='sense':return False
    try:
        if hid is None:import hid
        return not any(d.get('product_id') in SONY['sense'] and d.get('bus_type')==1
                       and d.get('usage_page')==1 and d.get('usage') in (4,5) and d.get('path')
                       for d in hid.enumerate(0x054c,0))
    except (ImportError,OSError,RuntimeError,AttributeError):
        # Let the route report driver errors rather than assuming Bluetooth.
        return False

def find_device(hid,kind):
    valve=kind in VALVE
    vid=0x28de if valve else 0x054c
    ids=VALVE[kind] if valve else SONY[kind]
    found={}
    for item in hid.enumerate(vid,0):
        if item.get('product_id') not in ids or item.get('bus_type')!=1:continue
        page=item.get('usage_page') or 0
        if valve:
            if page<0xff00 or item.get('usage')!=1:continue
        elif page!=1 or item.get('usage') not in (4,5):continue
        if item.get('path'):found[item['path']]=item
    if len(found)!=1:
        raise RuntimeError(f'Experimental {kind}: expected one visible supported USB interface, found {len(found)}. Check cable, mode and other controller apps.')
    return next(iter(found))

class USB:
    def __init__(self,kind):
        import hid
        self.hid=hid
        self.kind=kind
        self.path=find_device(hid,kind)
        self.dev=hid.device()
        self.dev.open_path(self.path)
    def connected(self):
        try:return find_device(self.hid,self.kind)==self.path
        except RuntimeError:return False
    def close(self):self.dev.close()

class Sony(USB):
    connection='USB'
    def __init__(self,opts):
        kind=opts['experimental']
        self.name='DualSense USB' if kind=='sense' else 'DualShock 4 USB'
        self.channels=4 if kind=='sense' and opts['translate'] else 2
        self.driving=Driving(opts) if kind=='sense' and (opts['adaptive'] or opts['shifts']) else None
        self.cached=None
        super().__init__(kind)
        self.dev.set_nonblocking(True)
        self.last_pad=None
    def read(self):
        for _ in range(32):
            data=self.dev.read(64)
            if not data:break
            if len(data)<12 or data[0]!=1:continue
            sense=self.kind=='sense'
            i=8 if sense else 5
            hat=data[i]&15
            buttons={name:bool(data[i]&(16<<j)) for j,name in enumerate(('x','a','b','y'))}
            for j,name in enumerate(('lb','rb','l2','r2','back','start','ls','rs')):
                buttons[name]=bool(data[i+1]&(1<<j))
            for j,name in enumerate(('up','right','down','left')):
                buttons['dpad_'+name]=hat<8 and (hat-2*j)%8 in (7,0,1)
            t=5 if sense else 8
            self.last_pad=dict(buttons=buttons,lt=data[t],rt=data[t+1],
                lx=(data[1]-127.5)/127.5,ly=(127.5-data[2])/127.5,
                rx=(data[3]-127.5)/127.5,ry=(127.5-data[4])/127.5)
        return self.last_pad
    def send(self,report):
        if self.dev.write(report)!=len(report):raise OSError('Short Sony USB report')
        self.cached=report
    def write(self,v):
        if not any(v) and self.driving:self.driving.reset()
        self.send(sony_report(self.kind,v if self.channels==4 else (0,0,*v[2:])))
    def live(self,e,t,v):
        data=sony_report('sense',v,self.driving.frame(e,t,v))
        if data!=self.cached:self.send(data)
    def close(self):
        try:self.write(ZERO)
        finally:super().close()

class Pads:
    name='Steam Controller (latest) • four-channel trackpad route'
    connection='XInput and Valve USB trackpad interface'
    channels=4
    refresh_pads=True
    def __init__(self,xi):
        self.xi=xi
        self.usb=USB('steam_controller')
        self.at=[-1.,-1.]
    def read(self):return self.xi.read()
    def connected(self):return self.xi.connected() and self.usb.connected()
    def write(self,v):
        self.xi.write((0,0,*v[2:]))
        now=time.monotonic()
        for i,value in enumerate(v[:2]):
            if value and now-self.at[i]>=.024:
                report=pulse(i,value)
                if self.usb.dev.send_feature_report(report)!=len(report):raise OSError('Trackpad pulse rejected')
                self.at[i]=now
    def close(self):
        try:self.xi.close()
        finally:self.usb.close()

def open_route(opts):
    key=opts['experimental']
    if key in SONY:return Sony(opts)
    if key not in ('steam_deck','steam_controller','virtual'):
        raise ValueError('Choose an experimental device first.')
    from minput import XInputRoute
    xi=XInputRoute(required_slot=0)
    if key=='steam_controller' and opts.get('pads',True):
        try:return Pads(xi)
        except (RuntimeError,OSError,ImportError):
            xi.name='Steam Controller (two-motor XInput fallback; trackpad USB unavailable)'
            return xi
        except Exception:
            xi.close()
            raise
    if key=='steam_deck':
        xi.name='Steam Deck (two-motor XInput adaptation)'
    elif key=='steam_controller':
        xi.name='Steam Controller (two-motor fallback; trackpad translation disabled)'
    else:
        xi.name='Virtual XInput (experimental)'
    return xi
