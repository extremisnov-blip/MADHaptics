"""Heartbeat envelope and recovery latch for existing gameplay observations."""

def envelope(h,t):
    age=max(0,t-h['start'])
    if age>=5:return (0,0,0,0)
    # Match the original landing pulse and its slower decay, scaled to five seconds.
    p=max(0,min(1,(age-1.875)/3.125))
    if t>=h['next']:
        h['pulse']=t
        h['next']=t+.30+.95*p
    phase=t-h['pulse']
    pulse=1 if phase<.075 else .52 if .105<=phase<.17 else 0
    v=round(h['amp']*(1-p)**1.65*pulse)
    return (0,0,v,v)

class Adrenaline:
    def __init__(self):
        self.heart=None
        self.down=False
        self.last=-1e9
        self.recovery_at=-1e9
        self.paths={}
    def recover(self,t):
        if self.down:
            self.down=False
            self.recovery_at=t
    def trigger(self,t,amp,source):
        if self.down or t-self.last<.55:return False
        self.down=True
        self.last=t
        self.heart=dict(start=t,amp=amp,source=source,next=t,pulse=t)
        return True
    def cancel(self):
        self.heart=None
