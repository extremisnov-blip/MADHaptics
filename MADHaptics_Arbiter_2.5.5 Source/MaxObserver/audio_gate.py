"""Host-side bounded audio windows; no audio can enter the motor path."""
import math

# Observe selected game animation sequences, not ambient gameplay. A path match is
# an asset hint only, not proof of the emitting actor's ownership.
def eligible(paths):
    if not paths or any('/mmax/' not in str(p).lower() for p in paths):return None
    for p in paths:
        n=str(p).lower().rsplit('/',1)[-1]
        if 'mmax' not in n:continue
        if any(x in n for x in ('shiv','reversal','takedown','execution','finisher','fury_suplex','fury_piledriver','fury_fireman','fury_throw','perfect_parry','parry_perfect')) and not any(x in n for x in ('idle','ready','react','equip','holster')):
            return str(p)
    return None

class AudioGate:
    """First sample arms; fresh observations extend; absence closes after 550ms.
    Max 12 seconds per window, 1s quiet gap after hard cap. Post is asynchronous.
    An agent-side lease also expires if host stalls or stops.
    """
    def __init__(self, post, note):
        self.post=post;self.note=note;self.active=False;self.start=0.;self.last=0.;self.last_post=0.;self.path=None;self.number=0;self.cooldown=0.
    def observe(self,paths,clock,duration,weight,now):
        p=eligible(paths)
        if not p or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in (clock,duration,weight)) or weight<.025 or duration<=0 or now<self.cooldown:return
        if not self.active:
            self.number+=1;self.start=now;self.active=True;self.last=now;self.path=p
            self.note('audio_window_host_open',window=self.number,clip_path=p,clock_s=clock,duration_s=duration,ownership='Max asset candidate only')
            self._send(now)
        else:
            self.last=now
            if now-self.last_post>=.25:self._send(now)
    def _send(self,now):
        self.last_post=now
        self.post({'type':'audio_gate','payload':{'enabled':True,'window':self.number,'path':self.path,'lease_ms':max(50,min(850,int((self.start+12-now)*1000)))}})
    def tick(self,now):
        if self.active and (now-self.last>.55 or now-self.start>=12):
            hard=now-self.start>=12
            self.close('hard cap' if hard else 'clip observation ended')
            if hard:self.cooldown=now+1
    def close(self,reason):
        if self.active:
            self.active=False
            self.post({'type':'audio_gate','payload':{'enabled':False,'window':self.number}})
            self.note('audio_window_host_close',window=self.number,reason=reason)
