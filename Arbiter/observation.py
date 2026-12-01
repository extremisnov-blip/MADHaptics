"""Versioned local read-only feed. No commands accepted. Bounded nonblocking publisher."""
import socket, threading, queue, time, json
from intensity_settings import OPTIONS, scale_custom
from fifth_gear import FIFTH_GEAR_REVISION
VERSION=3
PORT=47823
ZERO=(0,0,0,0)
class Publisher:
    def __init__(self,port=PORT):
        self.port=port;self.attached=False;self.q=None;self.done=threading.Event();self.thread=None;self.seq=0;self.last=-1
    def __enter__(self):
        self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start();return self
    def __exit__(self,*exc):
        self.done.set()
        if self.thread:self.thread.join(.6)
    def publish(self,data):
        q=self.q
        if not self.attached or q is None:return
        self.seq+=1
        try:q.put_nowait(dict(type='frame',seq=self.seq,**data))
        except queue.Full:
            # Disconnect rather than quietly losing synchronization.
            self.attached=False;self.q=None
    def run(self):
        try:
            with socket.socket() as srv:
                srv.bind(('127.0.0.1',self.port));srv.listen(1);srv.settimeout(.2)
                while not self.done.is_set():
                    try:c,_=srv.accept()
                    except socket.timeout:continue
                    with c:
                        c.settimeout(.2);q=queue.Queue(256)
                        try:
                            c.sendall((json.dumps({'type':'hello','schema':VERSION,'clock':'monotonic_us','motor_order':['lt','rt','left_body','right_body']})+'\n').encode())
                            self.seq=0;self.q=q;self.attached=True
                            while self.attached and self.q is q and not self.done.is_set():
                                try:row=q.get(timeout=.15)
                                except queue.Empty:continue
                                c.sendall((json.dumps(row,separators=(',',':'),allow_nan=False)+'\n').encode())
                        except (OSError,ValueError):pass
                        finally:self.attached=False;self.q=None
        except OSError as e:print('Capture interface unavailable:',e,flush=True)

def snapshot(now,a,g,v,custom,claim,commanded,pressure):
    ready=bool(a.live and not a.fault and a.count and now-a.status_at<=a.STATUS_TTL)
    fresh=now-a.native_at<=a.NATIVE_TTL
    normal=bool(not g.driving and g.enabled and g.telegraph.active(now))
    pulse=bool(not g.driving and g.enabled and g.pulse.active and now<g.pulse.until)
    label=g.pulse.active[0] if pulse else None
    red=bool(not g.driving and g.enabled and g.telegraph.red_active(now))
    settings={k:getattr(a,k) for k in OPTIONS}
    return {'t_us':round(now*1e6),'ready':ready,'native':a.native if ready and fresh else ZERO,'native_u16':a.raw_native,'custom':a.custom_levels(custom),'hybrid':a.hybrid(now,custom,claim)[0] if ready else ZERO,'commanded':commanded,'pressure':pressure[1:] if pressure and now-pressure[0]<.18 else (None,None),'owner':a.owner,'native_only':a.native_only,'driving':g.driving,'claim':claim,'settings':settings,'replay':{'fifth_gear_revision':FIFTH_GEAR_REVISION,'native':a.native if fresh else ZERO,'origin_state':a.origin.state,'origin_proxy':a.origin_proxy,'proxy_scope':a.proxy_scope,'ready_body':a.ready_body_passthrough,'normal':normal,'normal_overlay':normal and not red and label not in ('counter_ready','limb_ready','counter_hit','critical'),'red':red,'pulse':pulse,'combat_origin_claim':bool(pulse and not a.ready_body_passthrough or red and not a.ready_body_passthrough),'combat_enabled':g.enabled,'combat_inputs':g.mixer.replay,'vehicle':v.replay_vehicle,'vehicle_claim':claim if g.driving else False,'gear':v.gear,'rpm':v.rpm,'rpm_level':v.rpm_level,'burnout_active':v.rev_active is not None,'airborne':v.airborne}}
