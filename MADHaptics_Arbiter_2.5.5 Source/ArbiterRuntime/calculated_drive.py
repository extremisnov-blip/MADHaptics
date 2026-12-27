"""Per-vehicle state. No controller I/O. Speed uses the game's own units."""
from collections import deque
from statistics import median
import math
from new_driving import shift_peak

def sat(x):return max(0.,min(1.,x))
def ease(x):
    x=sat(x)
    return x*x*(3-2*x)

class CruiseMemory:
    """Count steady seconds separately from the attenuation applied this frame."""
    curve=((0,1.),(3,1.),(5,.85),(10,.70),(20,.55),(40,.40),(60,.30))
    def __init__(self):
        self.seconds=self.pause=self.effort=self.strain=0.
        self.reference=None
        self.amount=0.

    @classmethod
    def remaining(cls,seconds):
        for (a,u),(b,v) in zip(cls.curve,cls.curve[1:]):
            if seconds<=b:return u+(v-u)*ease((seconds-a)/(b-a))
        return .30

    def update(self,dt,tx,s,rate,rt,load,rpm,demand):
        # Estimate extra work relative to recent cruising, not road inclination.
        strain=0.
        if load is not None and rpm is not None and self.reference is not None:
            l0,r0,d0=self.reference
            strain=sat((load-l0-.05)*5)*sat(max((rpm-r0-.02)*8,(demand-d0-.03)*5))
            # A high steady RPM alone must not block highway relaxation.
            strain=max(strain,sat((load-.89)*11)*sat((rpm-.53)*4)*sat((demand-.60)*3)*sat((load-l0)*8))
        self.strain+=(strain-self.strain)*(1-math.exp(-dt/.32))
        event=tx.kick_at is not None or tx.boost_at is not None or tx.feather_level>0
        settled=tx.stage in ('baseline','calm')
        delta=max((abs(v-rt) for _,v in tx.pedal.samples),default=0)
        aggressive=tx.boost_at is not None or rate>2.2 or delta>=38
        self.effort=max(0.,self.effort+(dt if aggressive else -dt*.5))
        steady=settled and s>6 and rt>=45 and rate<.8 and not event and not tx.pedal.moving
        if steady:
            self.pause=0.
            if self.strain<.35:
                self.seconds=min(60.,self.seconds+dt)
                if load is not None and rpm is not None:
                    current=(load,rpm,demand)
                    if self.reference is None:self.reference=current
                    else:self.reference=tuple(a+(b-a)*dt/8 for a,b in zip(self.reference,current))
        else:
            self.pause+=dt
            if self.pause>2:self.seconds=max(0.,self.seconds-4*dt)
            if self.effort>=2 or self.pause>=8 or s<=6:
                self.__init__()
                return 0.
        target=(1-self.remaining(self.seconds))*(1-self.strain)
        if event or not settled or aggressive or rt<35:
            self.amount=0.
        else:
            if not steady:target*=.45
            # Resume gently after a bend, restore pressure faster under load.
            self.amount+=max(-dt*3,min(dt*.55,target-self.amount))
        return self.amount

class LiveRoad:
    def __init__(self):
        self.memory=CruiseMemory()
        self.history=deque()
        self.top_since=None
        self.cap=None
        self.high=0
        self.qualified=0.
        self.wind_right=0
        self.cruise=0.
        self.velocity=None
        self.rate=0.
        self.last_gear=None
        self.bend_until=-1e9
        self.keep_shift=False
        self.at=None
        self.wind=0.
        self.in_band=False
        self.pressure=0.
        self.force=0.
        self.previous=None
        self.mode='idle'
        self.last_boost=-1e9
        self.audio=-1e9
        self.rising=False
        self.running=None
        self.ignition=None
        self.started=False
        self.zero_since=None
        self.boosting=False

    def boost_edge(self,t,v):
        if not v:
            if self.zero_since is None:self.zero_since=t
            return False
        edge=not self.boosting or self.zero_since is not None and t-self.zero_since>=.12
        self.zero_since=None
        self.boosting=True
        if edge:self.last_boost=t
        return edge

    def engine(self,t,value,entry):
        if entry is not None and not self.started and value and self.running!=1:
            self.rising=self.running==0
            self.ignition=t
        self.running=value
        if not value:self.ignition=None

    def wind_level(self,t,dt,g,s,rt,ground,boost,enabled):
        if not enabled:
            self.wind=self.qualified=self.wind_right=0.
            self.in_band=False
            self.history.clear()
            return 0
        if boost:self.last_boost=t
        if g>self.high:
            self.high=g
            self.history.clear()
            self.cap=None
        if not ground or s is None or g<1:
            self.history.clear()
            self.in_band=False
            self.wind=self.qualified=self.wind_right=0.
            return 0
        # Learn a sustained plateau, never a single peak, launch or nitro spike.
        if g==self.high and g>=1 and rt>=210 and s>8 and t-self.last_boost>1.2:
            if not self.history or t-self.history[-1][0]>=.045:self.history.append((t,s))
            # In a lower gear, wait for a longer plateau to rule out a delayed upshift.
            period=1.35 if g>=5 else 7.5
            while self.history and t-self.history[0][0]>period+.3:self.history.popleft()
            if len(self.history)>=12 and t-self.history[0][0]>=period:
                values=[v for _,v in self.history]
                m=median(values)
                if max(values)-min(values)<m*.045 and abs(median(values[-5:])-median(values[:5]))<m*.023:
                    self.cap=max(self.cap or 0,m)
        else:self.history.clear()
        ratio=s/self.cap if self.cap else 0
        self.in_band=(g==self.high and ratio>=(.84 if self.in_band else .855))
        self.wind=sat(self.wind+dt*(1/3 if self.in_band else -1))
        if self.in_band:self.qualified=min(8.,self.qualified+dt)
        elif not self.wind:self.qualified=0.
        else:self.qualified=max(0.,self.qualified-dt)
        rise=ease((self.qualified-3.)/5.)
        self.wind_right=round((2+3*ease((self.qualified-6.)/2.))*ease(self.wind))
        return round((10+5*rise)*ease(self.wind))

    def mix(self,t,car,base,s,ground,shift,inputs):
        tx=car.drive_texture
        g=int(tx.effective_gear or 0)
        dt=min(.10,max(0,t-self.at)) if self.at is not None else 0
        if self.at is not None and t-self.at>.3:
            self.top_since=None
            self.memory=CruiseMemory()
            self.bend_until=-1e9
            self.keep_shift=False
            self.history.clear()
            self.previous=self.velocity=None
            self.pressure=self.force=self.wind=self.qualified=self.cruise=0.
        self.at=t
        lt,rt=inputs[:2] if inputs else (0,0)
        top=car.calculated and getattr(car,'top_pressure',False)
        boost_signal=any(car.readings("boost",t))
        boosting=boost_signal or tx.boost_at is not None
        wind=self.wind_level(t,dt,g,s,rt,ground,boost_signal,car.drive_turbulence or top)
        # Qualify independently of body rumble and never re-use a stale four-second hold.
        if not top or not self.in_band or shift or lt>=45 or rt<35 or boosting or car.rev_active is not None:
            self.top_since=None
        elif self.top_since is None:self.top_since=t
        if not car.drive_turbulence:wind=self.wind_right=0
        tx.sustained_amount=ease(self.wind) if car.drive_turbulence else 0.
        valid=ground and g>=1 and lt<45 and s is not None and s>=.6 and car.rev_active is None
        gentle=(valid and car.calculated and car.drive_cruise and s>6 and rt<180
                and tx.boost_at is None and self.rate<2.2 and self.memory.seconds>0)
        if not gentle:
            self.bend_until=-1e9
            self.keep_shift=False
        if shift and g!=self.last_gear:
            down=gentle and self.last_gear==g+1
            recovery=gentle and self.last_gear==g-1 and t<self.bend_until
            self.keep_shift=down or recovery
            self.bend_until=t+6 if down else -1e9
            if self.keep_shift:
                self.memory.seconds*=.85
                self.memory.amount=0.
                self.memory.reference=None
                self.memory.strain=0.
        self.last_gear=g if valid else None
        if not shift:self.keep_shift=False
        if not valid or shift:
            if not self.keep_shift:self.memory=CruiseMemory()
            self.pressure=self.force=0.
            self.previous=None
            self.cruise=0.
            self.velocity=None
            self.mode='handoff'
            return base
        left,right,lm,rm=base
        if self.velocity is None:self.velocity=(t,s)
        stamp,old=self.velocity
        if t-stamp>=.18:
            self.rate=abs(s-old)/(t-stamp)
            self.velocity=(t,s)
        stable=rt>=45 and s>6 and self.rate<.8 and tx.boost_at is None and tx.stage in ('baseline','calm')
        if car.calculated:
            self.cruise=0.
            if car.drive_cruise:
                def signal(key):
                    samples=car.readings(key,t)
                    return sat(median(samples)) if samples else None
                accelerator=signal('accelerator')
                demand=rt/255 if accelerator is None else min(rt/255,accelerator)
                self.cruise=self.memory.update(dt,tx,s,self.rate,rt,signal('load'),signal('rpm'),demand)
            elif self.memory.seconds or self.memory.pause:
                self.memory=CruiseMemory()
        else:
            self.cruise=sat(self.cruise+dt*(.5 if stable and car.drive_cruise else -4))
        if car.calculated and rt>=35 and tx.stage in ('climb','settle','baseline','calm'):
            if self.previous is None:self.previous=(t,s)
            a,v=self.previous
            if t-a>=.115:
                self.force+=.35*(sat((s-v)/(5*(t-a)))-self.force)
                self.previous=(t,s)
            def read(k,default):
                vals=car.readings(k,t)
                return sat(median(vals)) if vals else default
            demand=min(rt/255,read('accelerator',rt/255))
            load=read('load',demand)
            rpm=read('rpm',None)
            if rpm is None:
                self.mode='speed'
                rev=sat(s/(self.cap or max(8,7*g)))
            else:
                self.mode='rpm'
                rev=sat((rpm-.22)/.72)
            # Weight low gears by pickup, upper gears by load. Ease into cruise.
            top=(5,5,7,10,13)[min(g,5)-1]
            dynamic=.60*rev**1.5+.40*self.force
            extra=6*self.force if car.drive_strong_climb else 0
            goal=demand*(1.5+(top+extra)*dynamic*(.55+.45*load))
            if car.drive_turbulence:goal*=1-.40*ease(self.wind)
            self.pressure+=(goal-self.pressure)*(1-math.exp(-dt/(.16 if goal>self.pressure else .30)))
            k=1-ease((t-tx.kick_at-.095)/.30) if tx.kick_at is not None else 0.
            peak=shift_peak(g)
            # Keep the kick and its climb on the same pre-gain reference.
            borrow=tx.strong_fraction if tx.stage in ('climb','settle') else 0
            ramp=ease(tx.age/max(.01,tx.rise_seconds or 1))
            if tx.stage=='settle':ramp=1-ease((tx.age-(tx.rise_seconds or 1))/3)
            ceiling=tx.climb_peak if tx.climb_peak is not None else peak
            pressure=max(self.pressure,ceiling*borrow*ramp)
            accent=peak*tx.kick_scale
            # This branch replaces the texture triggers. Keep the pressure filter at unity.
            if getattr(car,'dev_mix',False):
                accent=2*round(accent)
                if tx.stage in ('climb','settle'):
                    pressure+=ramp*(round(round(pressure)*1.5)-pressure)
            right=round(pressure*(1-k)+accent*k)
            left=round(min(3,self.pressure*.17)*(1-k)+accent*k)
        else:
            self.pressure=self.force=0.
            self.previous=None
            self.mode='coast'
        if self.top_since is not None and tx.kick_at is None and not tx.feather_level and tx.stage in ('baseline','calm','settle','climb'):
            age=t-self.top_since-4.
            if age>=0:
                floor=11 if int(age*40+1e-8)%2 else 8
                level=round(floor*ease(age/.5))
                if getattr(car,'dev_mix',False):level=round(level*1.5)
                right=max(right,level)
        if self.cruise:
            factor=1-self.cruise if car.calculated else 1-.42*ease(self.cruise)
            left,right=round(left*factor),round(right*factor)
        if tx.kick_at is None and tx.boost_at is None:
            right=max(right,tx.feather_level)
        return left,right,max(lm,wind),max(rm,self.wind_right)
