"""Shared fourth/fifth traversal envelopes; independent full-climb budgets."""
from intensity_settings import FIFTH_OPTIONS
import math

def burnout_levels(age):
    power=round(75-25*math.cos(2*math.pi*age/.18))
    kick=100 if age%.40<.31 else 50
    return (power,power,kick,kick)
FIFTH_GEAR_REVISION=3
# full steady, repeat peak, repeat steady, floor. Logical percentages.
PROFILES={'conservative':(20,20,10,5),'default':(30,35,20,10),'intense':(50,55,35,20)}
FOURTH={k:(35,15,8,4) for k in FIFTH_OPTIONS}

class FifthGearTexture:
    def __init__(self,gear=5):
        self.gear=gear;self.profiles=FOURTH if gear==4 else PROFILES;self.reset()
    def reset(self):
        self.high_available=True;self.first_low=None;self.end_episode()
    def end_episode(self):
        self.start=None;self.kind=None;self.active=False;self.last=0;self.values=dict.fromkeys(FIFTH_OPTIONS,0)
        self.low_since=None;self.rearmed=False
    @property
    def conservative_start(self):return self.start
    @property
    def conservative_kind(self):return self.kind
    def suspend(self):
        self.end_episode();self.first_low=None
    def interrupt(self):
        self.low_since=None;self.rearmed=False;self.first_low=None;self.active=False
    @staticmethod
    def smooth(x):
        x=max(0,min(1,x));return x*x*(3-2*x)
    def observe_first(self,now,rpm,valid):
        if not valid:self.first_low=None;return
        if rpm<=.45:self.first_low=(rpm,now)
        elif self.first_low is not None:
            low,t=self.first_low
            if now-t>2:self.first_low=None
            elif rpm>=.65 and rpm-low>=.20:self.high_available=True;self.first_low=None
    def value(self,age,level,preset):
        full_hold,peak,hold,floor=self.profiles[preset]
        if self.kind=='full':
            # Keep the measured RPM climb during the first 0.8 s, then settle gently.
            if age<.8:return level
            if age<1.2:return level+(full_hold-level)*self.smooth((age-.8)/.4)
            hold=full_hold;steady_end=5.2
        else:
            if age<.6:return peak*self.smooth(age/.6)
            if age<1:return peak+(hold-peak)*self.smooth((age-.6)/.4)
            steady_end=5.
        return max(floor,hold-2*max(0,age-steady_end))
    def apply(self,now,dt,level,rpm_level,eligible,setting='default',speed=None,*,in_fifth=None,observed_rpm=True,climb_level=None):
        if in_fifth is None:in_fifth=eligible
        if not in_fifth:
            self.end_episode();self.last=level;self.values=dict.fromkeys(FIFTH_OPTIONS,level);return level
        self.active=bool(eligible)
        if not eligible:
            self.low_since=None;self.rearmed=False;self.values=dict.fromkeys(FIFTH_OPTIONS,0);self.last=0;return 0
        if self.start is None and level>0:
            self.start=now;self.kind='full' if self.high_available else 'quiet';self.high_available=False
        # A sustained gear episode never replays the climb simply because RPM fluctuates.
        # A new stable gear entry gets a new (usually quiet) envelope.
        self.values={k:round(self.value(max(0,now-self.start),level,k)) if self.start is not None else 0 for k in FIFTH_OPTIONS}
        self.last=self.values[setting];return self.last

class BurnoutRelease:
    """Tail from last actual active output; no tail after stale/unsafe state."""
    DURATION=1.2
    def __init__(self):self.clear()
    def clear(self):self.last=None;self.start=None;self.peak=None;self.active_since=None;self.duration=self.DURATION;self.kind=None
    def active(self,levels,now=None,kind=None):
        # Releasing the brake can end burnout but start single-pedal revving.
        # Carry the old tail through that handover without summing the amplitudes.
        preserve=kind=='stationary' and (self.kind=='burnout' or (self.kind=='stationary' and self.start is not None))
        if preserve and self.kind=='burnout':self.release(now)
        if self.active_since is None:self.active_since=now
        self.last=tuple(levels);self.kind=kind
        if not preserve:self.start=None;self.peak=None
    def release(self,now):
        if self.last is not None:
            self.peak=self.last;self.start=now;self.last=None
            if self.active_since is not None:
                age=now-self.active_since;self.duration=.25 if age<.3 else .5 if age<1 else .8 if age<3 else 1.2
            self.active_since=None;self.kind=None
    def value(self,now):
        if self.start is None:return (0,0,0,0)
        age=max(0,now-self.start)
        if age>=self.duration:self.start=None;self.peak=None;return (0,0,0,0)
        return tuple(round(v*(1-age/self.duration)**2) for v in self.peak)
