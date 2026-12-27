"""Optional speed pressure and animation-scoped platform traversal."""
from collections import deque
from statistics import median
import math
import re

def smooth(x):
    x=max(0,min(x,1))
    return x*x*(3-2*x)

class SpeedPressure:
    """Never modify the underlying fifth-gear timer or full-climb allowance."""
    def __init__(self):
        self.history=deque(maxlen=80)
        self.reference=44.
        self.last_speed=self.last_tick=-1e9
        self.speed=self.amount=0.
        self.active=False

    def observe(self,t,v,gear,boost):
        if not math.isfinite(v) or not 0<=v<300 or t<self.last_speed:return
        if t-self.last_speed>.45:self.history.clear()
        self.speed=v
        self.last_speed=t
        if gear!=5 or boost or self.active or v<24:
            self.history.clear()
            return
        self.history.append((t,v))
        while self.history and self.history[0][0]<t-2.0:self.history.popleft()
        if self.history and t-self.history[0][0]>=1.15:
            speeds=[s for _,s in self.history]
            if max(speeds)-min(speeds)<1.35:
                self.reference=median(speeds)

    def apply(self,t,drive,base,log):
        dt=min(.05,max(0,t-self.last_tick))
        self.last_tick=t
        contact=drive.readings('contact_candidate',t,.2)
        brake=drive.input and t-drive.input[2]<.18 and drive.input[0]>=45
        eligible=(drive.gear==5 and drive.traversal and not drive.airborne and contact
                  and median(contact)>0 and not brake and not drive.braking
                  and not drive.conflict and 'gear' not in drive.pulses and drive.rpm_hold>0)
        target=0.
        if eligible and 0<=t-self.last_speed<.32:
            # Ignore ordinary cruising variance. Reach full pressure near +10% speed.
            target=smooth((self.speed/self.reference-1.025)/.075)
        if not eligible:self.amount=0.
        else:
            rate=.105 if target>self.amount else .265
            self.amount+=(target-self.amount)*(1-math.exp(-dt/rate))
            if self.amount<.005 and not target:self.amount=0.
        rt=round(base[1]+max(0,85-base[1])*self.amount)
        if (rt>base[1])!=self.active:
            self.active=rt>base[1]
            log('Fifth speed pressure',active=self.active,speed=self.speed,reference=self.reference,baseline=base[1])
        return base[0],rt,base[2],base[3]

PLATFORM=re.compile(r'^sk012_mmax_fby_wi_platform_((?:2m_)?enter_bottom|exit_still)_lf(?:_jerrycan|_weapon)?[.]ban$')
GRIP=re.compile(r'^(?:(?:snd_)?plr_climb_interaction|handplant_climb|plr_foley_handplant)(?:_\d+)?$')
class Platform:
    def __init__(self):
        self.start=self.last=self.end=-1e9
        self.live=self.gripped=False
        self.phase=0.
    def cancel(self,e,t):
        self.live=self.gripped=False
        self.end=t
        e.effects[:]=[x for x in e.effects if not x[4].startswith('Platform ')]
    def grip(self,e,t):
        if self.gripped:return
        self.gripped=True
        self.grip_at=t
        self.click(e,t,'grip',12)
        e.pulse(t,'Platform pull accent',(0,0,9,7),.045,.09,63,.34)
    @staticmethod
    def click(e,t,label,strength):
        e.effect(t,'Platform '+label,.30,
                 lambda a:(0,0,strength,0) if a<.15 else (0,0,0,strength),63)
    def finish(self,e,t):
        self.live=False
        self.end=t
        self.click(e,t,'settle',8)
    def anim(self,e,t,n,row):
        match=PLATFORM.fullmatch(n)
        if not match:return
        c=row.get('clock_s');dur=row.get('duration_s')
        if not isinstance(c,(float,int)) or not isinstance(dur,(float,int)) or not 0<=c<=dur+.05:return
        if match[1]=='exit_still':
            if self.live and t-self.start>.32 and t-self.last<.45:self.finish(e,t)
            return
        if not self.live:
            if c>.45 or t-self.end<.45 or e.grand or e.melee or e.reservation(t):return
            e._position('foot',t,n)
            self.start=t
            self.gripped=False
            self.live=True
            e.say('Platform entry',clip=n)
        self.last=t
        self.phase=min(1,c/max(.1,dur))
    def audio(self,e,t,n):
        if not self.live or t-self.last>.35:return
        if GRIP.fullmatch(n):self.grip(e,t)
        elif n=='plr_foley_standup' and self.phase>=.60:self.finish(e,t)
    def update(self,e,t):
        if not self.live:return
        if e.inside(t) or e.grand or e.melee or t-self.last>.36 or t-self.start>4:
            self.cancel(e,t)
        elif t-self.start>=.16:self.grip(e,t)
    def pressure(self,t):
        if not self.gripped:return 0
        age=t-self.grip_at
        if age<.30:return round(1+4*smooth(age/.30))
        return round(5*(1-smooth((age-.30)/.50)))
