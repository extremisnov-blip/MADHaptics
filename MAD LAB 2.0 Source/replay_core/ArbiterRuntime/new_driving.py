"""Adaptive acceleration episode prototype. Channels LT, RT, left main, right main, percent."""
import math
ZERO=(0,0,0,0)
GAINS={'lowest':.25,'low':.375,'default':.5,'recommended':.5,'high':.75,'very_high':1.}
# Relative to the old authored values: Default is the previous Lowest.
KICK=dict.fromkeys(range(1,6),40*GAINS["default"]/GAINS["high"])
KICK_TIME=.095; KICK_FADE=.300; STRONG_SETTLE=3.; KICK_GUARD=.18; TURB_TAIL=1.0; BOOST_LOCK=0.0
# Main motor authored levels are absolute at High, not the old raw gain.
MAIN_GAIN={k:v/GAINS["high"] for k,v in GAINS.items()}
CLIMB_GAIN={**GAINS,"recommended":.625}
KICK_GAIN={**GAINS,"recommended":34/40*GAINS["high"]}
EVENT_GAIN={**GAINS,"recommended":GAINS["high"]}
EVENT_MAIN_GAIN={**MAIN_GAIN,"recommended":1.}
GEAR_MAIN_GAIN=.40
BURNOUT_MAIN_GAIN=.20
# RT peak, LT peak, seconds to peak, initial baseline dwell.
GEARS={1:(4,1,2.,2.),2:(4,2,2.5,2.5),3:(8,2,3.,3.),4:(10,3,3.,3.),5:(15,4,5.,5.)}
COAST={1:(1,1),2:(1,2),3:(1,3),4:(2,3),5:(2,4)}
STOP=.6;STOP_RESET=.75;BOOST_HOLD=.8;BOOST_FADE=.6
REPEAT_HOLD=1.5
MIN_RISE={1:2.,2:1.5,3:1.5,4:1.5,5:2.5}
BRAKE_GAIN=.65
REVERSE_STOP_DWELL=.12
REVERSE_MOVE=.85
CALM_FADE=.28

def smooth(x):
    x=max(0.,min(1.,x));return x*x*(3-2*x)

def phase(t):return int(math.floor(t/.025+1e-7))%2==0

def texture(t,lt,rt,low=(0,0)):
    return (lt,rt) if phase(t) else low

def scale(v,gain):
    return tuple(min(100,max(0,round(x*gain))) if x==0 else min(100,max(1,round(x*gain))) for x in v)

def density_gate(age,duration):
    """Decreasing on-time and increasingly spaced pulses, independent of poll count."""
    if age<0 or age>=duration:return False
    u=age/duration
    # Fractional pulse placement; minimum on-time at 1s release ~45 ms.
    windows=((0,.23),(.27,.40),(.46,.55),(.62,.68),(.77,.82),(.95,.995))
    return any(a<=u<b for a,b in windows)

def main_level(x,strength):
    return max(0,min(100,round(x*MAIN_GAIN[strength])))


SHIFT_PEAKS=(18,23,28,34,42)
def shift_peak(g):
    return SHIFT_PEAKS[min(5,max(1,g))-1]

class Pedal:
    """Intended 2.0 only. Keep pedal dynamics separate from authored climb peaks."""
    curve=(0,0,.05,.10,.18,.30,.45,.60,.78,.92,1.)
    def __init__(self):
        from collections import deque
        self.samples=deque()
        self.gear=self.up_at=None
        self.interval=self.scale=1.
        self.moving=False

    @classmethod
    def gain(cls,rt):
        x=min(10,max(0,rt*10/255))
        i=min(9,int(x))
        return cls.curve[i]+(x-i)*(cls.curve[i+1]-cls.curve[i])

    def observe(self,t,g,rt,shift):
        if self.samples and t-self.samples[-1][0]>.18:
            self.__init__()
        self.samples.append((t,rt))
        while t-self.samples[0][0]>.15:self.samples.popleft()
        values=[v for _,v in self.samples]
        self.moving=max(values)-min(values)>12
        if g!=self.gear:
            self.interval=1.
            if shift and self.gear and g>self.gear:
                if self.up_at is not None:
                    self.interval=max(.6,min(1.,1.2-.1*(t-self.up_at)))
                self.up_at=t
            else:self.up_at=None
            self.gear=g
        self.scale=self.gain(min(rt,sum(values)/len(values)))*self.interval

class ShiftResponse:
    """Per-vehicle upshift pace. Never learn from a release, brake, boost or telemetry gap."""
    reference={2:1.6,3:1.6,4:1.9,5:3.6}
    def __init__(self):
        self.typical=dict(self.reference)
        self.clear()

    def clear(self):
        from collections import deque
        self.track=deque()
        self.gear=None
        self.started=None
        self.weight=0.
        self.full=False

    def observe(self,t,g,rt,speed,shift):
        if speed is None or rt<35:
            self.clear()
            return
        if self.track and t-self.track[-1][0]>.18:self.clear()
        if self.gear!=g:
            self.weight=0.
            if shift and g in self.reference and self.gear==g-1 and self.track:
                elapsed=t-self.started
                span=t-self.track[0][0]
                gain=speed-self.track[0][1]
                ref=self.typical[g]
                if span>=.25 and elapsed>=.30:
                    rate=gain/span
                    # Fast ratio changes alone are insufficient. Require real pickup.
                    pace=1-smooth((elapsed/ref-1)/.65)
                    pickup=smooth((rate-1.)/3.)*smooth((gain-.4)/.8)
                    self.weight=pace*pickup
                    if self.full and rt>=230 and rate>=2 and .45*ref<=elapsed<=1.8*ref:
                        base=self.reference[g]
                        self.typical[g]=max(.7*base,min(1.6*base,.8*ref+.2*elapsed))
            self.started=t
            self.gear=g
            self.full=True
            self.track.clear()
        self.full=self.full and rt>=230
        self.track.append((t,speed))
        while t-self.track[0][0]>.65:self.track.popleft()

    def target(self,g,rt,ordinary):
        if rt<45:return ordinary
        if g==1:
            weight=smooth((rt/255-.70)/.25)
        else:
            weight=self.weight
        peak=max(34,shift_peak(g))
        aggressive=peak*(.75+.25*rt/255)
        return ordinary+weight*max(0,aggressive-ordinary)

class Feather:
    """One RT pulse per deliberate valley. Track its depth while pressure rises."""
    def __init__(self):
        self.high=self.low=None
        self.armed=False
        self.last=self.at=self.fired=-math.inf
        self.level=0

    def sample(self,t,rt):
        if self.high is None or t-self.last>.18:
            self.__init__()
            self.high=self.low=rt
        self.last=t
        if not self.armed:
            self.high=max(rt,self.high)
            if self.high-rt>=38:
                self.armed=True
                self.low=self.high=rt
                self.bottom=t
                self.at=-math.inf
        if self.armed:
            if rt<=self.low:
                self.low=rt
                self.bottom=t
            span=rt-self.low
            if span>=38 and t-self.fired>=.120:
                self.armed=False
                self.high=rt
                self.at=self.fired=t
                self.level=0
        if t-self.at<.12 and rt>=self.high-8:
            span=min(200,rt-self.low)
            peak=span*.16 if span<=100 else 16+(span-100)*.18 if span<=150 else 25+(span-150)*.30
            speed=min(1,span/max(1,1200*(t-self.bottom)))
            self.level=max(self.level,peak*(.35+.65*speed))
        return round(self.level*(1-smooth((t-self.at-.12)/.15))) if t-self.at<.27 else 0

class DriveTexture:
    def __init__(self):self.reset()
    def reset(self):
        self.body_settle=.35
        self.boost_main_only=False
        self.response=ShiftResponse()
        self.feather=Feather()
        self.feather_level=0
        self.launch_pending=True
        self.pedal=Pedal()
        self.climb_peak=None
        self.kick_scale=1.
        self.reinforced=False
        self.gear=None;self.start=None;self.stop_at=None;self.instances=0;self.seen=set();self.quiet=False
        self.masked_shift=None
        self.boost_at=None;self.last_boost=-math.inf;self.coast_at=None;self.turb_level=0.;self.kick_at=None;self.last_kick=-math.inf;self.kick_block=False;self.stage='idle';self.was_accel=False;self.high_speed=None;self.low_speed=None;self.speed_drop=False;self.age=0.;self.last_sample=None
        self.first_fifth_seen=False;self.strong_fraction=0.;self.fast_next=0.;self.sustained_since=None;self.sustained_gear=None;self.sustained_amount=0.;self.sustained_release=None;self.factor=1.;self.rise_seconds=None;self.chain_eligible=False;self.chain_observations=0
        self.fifth_turb_seen=False;self.turb_block=False;self.turb_upshift_qualified=False;self.strong_climb=False;self.last_forward_seen=None;self.turbulence_enabled=True;self.turb_gear=None;self.turb_started=None;self.turb_decay_at=None;self.turb_decay_duration=0.;self.turb_release_at=None;self.turb_release_from=(0,0);self.turb_last=(0,0);self.turb_nominal=(0,0);self.forward_gear=None;self.reverse_ready=False;self.reverse_confirmed=False;self.reverse_stop_at=None;self.reverse_ready_until=None;self.effective_gear=None;self.boost_status='idle'
    def suspend(self,clear_boost=True):
        self.masked_shift=None
        self.response.clear()
        self.feather=Feather()
        self.feather_level=0
        self.launch_pending=True
        self.pedal=Pedal()
        self.climb_peak=None
        self.kick_scale=1.
        self.reinforced=False
        self.gear=None;self.start=None;self.was_accel=False;self.stage='idle';self.high_speed=None;self.low_speed=None;self.speed_drop=False;self.age=0.;self.last_sample=None
        self.clear_aux();self.cancel_chain();self.rise_seconds=None;self.reverse_stop_at=None;self.reverse_ready=False;self.reverse_ready_until=None
        if clear_boost:
            self.boost_at=None;self.boost_status='idle';self.boost_main_only=False;self.reverse_ready=False;self.reverse_confirmed=False;self.reverse_stop_at=None;self.effective_gear=None
    def clear_turbulence(self):
        self.turb_gear=None;self.turb_started=None;self.turb_decay_at=None;self.turb_decay_duration=0.
        self.turb_release_at=None;self.turb_release_from=(0,0);self.turb_last=(0,0);self.turb_nominal=(0,0);self.turb_level=0.
    def clear_aux(self):
        self.coast_at=None;self.clear_turbulence();self.clear_sustained();self.kick_at=None
    def clear_sustained(self):
        self.sustained_since=None;self.sustained_gear=None;self.sustained_amount=0.;self.sustained_release=None
    def sustained_turbulence(self,t,g,rt,accel,strength):
        # Calm is the quiet continuation of baseline, not a new climb.
        if not self.turbulence_enabled or g not in (4,5):
            self.clear_sustained();return (0,0)
        if self.sustained_gear!=g:
            self.clear_sustained();self.sustained_gear=g
        eligible=accel and rt>=230 and self.stage in ('baseline','calm') and self.boost_at is None
        if eligible:
            if self.sustained_since is None:self.sustained_since=t
            target=smooth((t-self.sustained_since-5.)/3.)
        else:
            self.sustained_since=None;target=0.
        if target>0:
            self.sustained_release=None;self.sustained_amount=target
        elif self.sustained_amount>0:
            if self.sustained_release is None:self.sustained_release=(t,self.sustained_amount)
            a,level=self.sustained_release;self.sustained_amount=level*(1-smooth((t-a)/1.))
        nominal=(1 if int(t/.18)%2==0 else 0) if g==4 else (4 if int(t/.2)%2==0 else 3)
        # Fixed low-amplitude High reference for Recommended, with density fade
        # preserving the 1% fourth-gear motor even at fractional envelope levels.
        level=main_level(nominal,'high' if strength=='recommended' else strength)
        amount=self.sustained_amount
        if g==4:out=level if (t%0.12)/.12<amount else 0
        else:out=round(level*amount)
        return (out,out)
    def start_turbulence(self,t,g):
        self.clear_turbulence()
        if g not in (4,5) or self.turb_block or not self.turbulence_enabled or not self.turb_upshift_qualified:return
        self.turb_gear=g;self.turb_started=t
        self.turb_decay_duration=(2. if self.fifth_turb_seen else 4.) if g==5 else 2.
        if g==5:self.fifth_turb_seen=True
    def turbulence(self,t,g,accel,strength):
        if not self.turbulence_enabled or self.turb_block:
            self.clear_turbulence();return (0,0)
        if self.turb_gear!=g:return (0,0)
        age=max(0,t-self.turb_started)
        if not accel:
            if self.turb_release_at is None:
                self.turb_release_at=t
                # Release the envelope, not just an off-phase sample of texture.
                self.turb_release_from=self.turb_nominal
            a=t-self.turb_release_at
            if a>=TURB_TAIL:self.clear_turbulence();return (0,0)
            l,r=self.turb_release_from
            out=(l if density_gate(a,TURB_TAIL) else 0,
                 round(r*(1-smooth(a/TURB_TAIL))) if g==1 else r if density_gate(a,TURB_TAIL) else 0)
        else:
            nominal=main_level(2 if g==1 else 1 if g in (2,4) else 4 if int(age/.20)%2==0 else 3,strength)
            ready=self.stage in ('baseline','calm')
            if getattr(self,'calculated',False):
                # Preserve RC8 body timing independently of the new trigger ceiling.
                ready=self.age>=(self.rise_seconds or GEARS[g][2])+self.body_settle-1e-8
            if ready and self.turb_decay_at is None:self.turb_decay_at=t
            if self.turb_decay_at is not None:
                a=t-self.turb_decay_at;duration=self.turb_decay_duration
                if a>=duration:self.clear_turbulence();return (0,0)
                # First-gear right motor uses an ordinary amplitude fade; others use density.
                l=nominal if density_gate(a,duration) else 0
                r=round(nominal*(1-smooth(a/duration))) if g==1 else l
                self.turb_nominal=(round(nominal*(1-a/duration)),round(nominal*(1-a/duration)))
                out=(l,r)
            else:
                self.turb_nominal=(nominal,nominal)
                out=(nominal,nominal) if g not in (2,4) or int(age/.18)%2==0 else (0,0)
        if getattr(self,'live_mode',False):
            # Only the texture channel is capped. Shifts and kickstarts mix later.
            right=2
            if not accel:right=round(2*(1-smooth(a/TURB_TAIL)))
            elif self.turb_decay_at is not None:right=round(2*(1-smooth(a/self.turb_decay_duration)))
            out=(out[0],right)
        self.turb_last=out;self.turb_level=out[0]
        return out
    def coast_levels(self,t,g,base,gain):
        if self.coast_at is None:self.coast_at=t
        a=t-self.coast_at
        left=(0,0,scale((1 if g<=2 else 2,),gain/.5)[0],0)
        right=(0,0,0,scale((1,),gain/.5)[0])
        def blend(x,y,u):
            u=smooth(u);return tuple(round(v*(1-u)+w*u) for v,w in zip(x,y))
        if a<2:return base
        if a<4:return blend(base,left,(a-2)/2)
        if a<5:return left
        if a<7:return blend(left,right,(a-5)/2)
        return right
    def cancel_chain(self):
        self.factor=1.;self.chain_eligible=False;self.chain_observations=0;self.fast_next=0.
    def direction(self,t,gear,inputs,speed,valid):
        # Speed is unsigned: require an observed stop, then confirmed -1 gear and movement.
        if not valid or gear is None or inputs is None or speed is None:
            self.reverse_stop_at=None
            self.reverse_ready=False;self.reverse_ready_until=None
            self.effective_gear=None if gear==-1 or (gear==0 and self.reverse_confirmed) else gear
            return self.effective_gear
        lt,rt=inputs[:2]
        if gear>0:self.forward_gear=min(5,int(gear));self.reverse_confirmed=False
        if speed<=STOP:
            if self.reverse_stop_at is None:self.reverse_stop_at=t
            if t-self.reverse_stop_at>=REVERSE_STOP_DWELL-1e-8:
                self.reverse_ready=True;self.reverse_ready_until=t+.65
        else:
            self.reverse_stop_at=None
            # Gear confirmation is debounced; allow a short brake-only transition
            # from a measured stop, but discard permission on forward throttle.
            if (self.reverse_ready_until is None or t>self.reverse_ready_until
                    or (gear>0 and (rt>=45 or lt<45))):
                self.reverse_ready=False;self.reverse_ready_until=None
        if gear==-1 and self.reverse_ready and speed>=REVERSE_MOVE and lt>=45 and rt<30:
            self.reverse_confirmed=True;self.reverse_ready=False;self.reverse_ready_until=None
        if gear==-1 and not self.reverse_confirmed:
            self.effective_gear=self.forward_gear if speed>STOP else 0
        else:self.effective_gear=gear
        return self.effective_gear
    @property
    def boost_blocks_climb(self):
        # Intended keeps tracking the pedal and shifts behind the boost envelope.
        return self.boost_at is not None and not getattr(self,'calculated',False)

    def adapt_on_shift(self,g,accel,t):
        old=self.gear;self.fast_next=0.
        if (old in GEARS and g==old+1 and accel and self.chain_eligible and self.start is not None
                and not self.boost_blocks_climb and self.age>=.20):
            ratio=max(.5,min(1.,self.age/GEARS[old][2]))
            # Compare to the original timing, never compound shortened durations.
            if self.chain_observations==0:self.factor=ratio
            else:self.factor=.55*self.factor+.45*ratio
            self.chain_observations+=1
            # Eligibility requires THIS actual early upshift, not merely remembered factor.
            if ratio<.90:self.fast_next=min(1.,(1-self.factor)/.5)
        else:self.cancel_chain()
        self.rise_seconds=max(MIN_RISE[g],GEARS[g][2]*self.factor) if g in GEARS else None
    def count(self,g):
        if g<1:self.quiet=False;return
        self.quiet=g in self.seen;self.instances+=1;self.seen.add(g)
    def shift_target(self,g,rt):
        ordinary=shift_peak(g)*self.pedal.scale
        target=self.response.target(g,rt,ordinary)
        full=self.full_weight(g,rt)
        return target+full*max(0,max(34,shift_peak(g))-target)

    def full_weight(self,g,rt):
        if not getattr(self,'strong_rpm',False) or g<1:return 0.
        return smooth((rt/255-.70)/.20)

    def boost(self,t,confirmed=False,main_only=False):
        # Do not restart the trigger envelope on duplicate confirmations.
        if not confirmed and (t-self.last_boost<BOOST_LOCK or (self.boost_at is not None and t-self.boost_at<BOOST_HOLD+BOOST_FADE)):return False
        self.last_boost=t;self.boost_at=t;self.boost_status='confirmed';self.boost_main_only=bool(main_only)
        if self.boost_blocks_climb:
            self.cancel_chain()
            self.kick_at=None
        return True
    def boost_levels(self,t,base,strength,trigger_gain=1):
        if self.boost_at is None:return base
        a=t-self.boost_at
        if a<0:return base
        if a>=BOOST_HOLD+BOOST_FADE:self.boost_at=None;self.boost_status='idle';self.boost_main_only=False;return base
        gain=GAINS[strength];peak=(32,32) if strength=="recommended" else scale((36,36),gain)
        target=tuple(x*trigger_gain for x in peak)  # Fade into the already resolved road levels.
        self.boost_status='steady' if a<BOOST_HOLD else 'recovering'
        if a>=BOOST_HOLD:
            u=smooth((a-BOOST_HOLD)/BOOST_FADE);target=tuple(round(x*(1-u)+y*u) for x,y in zip(target,base[:2]))
        return (*target,*base[2:])
    def sample(self,t,gear,inputs,speed,valid,shift=False,cruise=False,strength='default',direction_checked=False):
        dt=0 if self.last_sample is None else max(0,min(.12,t-self.last_sample));self.last_sample=t
        if not valid or gear is None or inputs is None:
            self.suspend(clear_boost=False);return ZERO
        raw_gear=gear
        if not direction_checked:gear=self.direction(t,gear,inputs,speed,valid)
        else:gear=self.effective_gear
        if gear is None:self.suspend(clear_boost=False);return ZERO
        g=int(gear);g=min(g,5) if g>0 else g
        lt,rt=inputs[:2];threshold=35 if self.was_accel else 45
        accel=(rt>=threshold and lt<95) if g>0 else (lt>=threshold and rt<95) if g==-1 else False
        if getattr(self,'calculated',False):
            if g<1 or lt>=45:
                self.pedal=Pedal()
                self.response.clear()
            else:
                self.response.observe(t,g,rt,getattr(self,'response_speed',speed),shift)
                self.pedal.observe(t,g,rt,shift)
        if g<1 or lt>=45 or shift or self.boost_at is not None or self.gear!=g:
            self.feather=Feather()
            self.feather.sample(t,rt)
            self.feather_level=0
        else:
            self.feather_level=self.feather.sample(t,rt)
        if raw_gear==-1 and not self.reverse_confirmed:accel=False
        moving=speed is not None and speed>STOP
        # Observe actual confirmed gear and actual pedal release independently of
        # speed-drop inference, missing samples, neutral and the shift pause.
        if g in GEARS:
            if self.last_forward_seen is not None and g<self.last_forward_seen:
                self.turb_block=self.kick_block=True;self.turb_upshift_qualified=False
                self.clear_turbulence();self.kick_at=None
            elif self.last_forward_seen is not None and g>self.last_forward_seen:
                self.turb_block=self.kick_block=False;self.turb_upshift_qualified=bool(shift)
            self.last_forward_seen=g
            if rt<35 and lt<45:
                self.kick_block=False
        if g==-1 and self.reverse_confirmed:
            self.last_forward_seen=None;self.turb_block=self.kick_block=False;self.turb_upshift_qualified=False
        if g==-1 and not moving:accel=False
        if speed is not None and speed<=STOP and not accel:
            if self.stop_at is None:self.stop_at=t
            if t-self.stop_at>=STOP_RESET-1e-9:
                self.launch_pending=True
                self.seen.clear();self.instances=0;self.fifth_turb_seen=False;self.first_fifth_seen=False;self.cancel_chain();self.stop_at=t;self.last_forward_seen=None;self.turb_block=self.kick_block=False;self.turb_upshift_qualified=False
        else:self.stop_at=None
        if g==0 and moving and self.gear in (-1,1,2,3,4,5):g=self.gear;accel=False
        if g not in (-1,1,2,3,4,5) or (not accel and not moving):
            self.clear_aux();self.cancel_chain();self.start=None;self.gear=g;self.was_accel=False;self.stage='idle';self.high_speed=None;self.low_speed=None;self.speed_drop=False
            return ZERO
        changed=g!=self.gear
        # Pedal release, brake, legacy boost or speed loss break the fast-shift chain.
        if not accel or self.boost_blocks_climb or lt>=45:self.cancel_chain()
        if changed and speed is not None and self.high_speed is not None and self.high_speed-speed>=max(.7,.04*self.high_speed):self.cancel_chain()
        if changed:
            self.clear_turbulence();self.clear_sustained()
            if g==1:self.fifth_turb_seen=False;self.first_fifth_seen=False
            self.kick_at=None
            self.adapt_on_shift(g,accel,t)
            if not shift:self.fast_next=0.
            self.gear=g;self.start=None;self.high_speed=speed;self.low_speed=None;self.speed_drop=False
            if g>0:self.seen={n for n in self.seen if abs(n-g)<2}
            else:self.seen.clear()
        if shift:
            if not accel or lt>=45 or self.boost_blocks_climb:self.rise_seconds=None
            self.clear_turbulence();self.clear_sustained();self.kick_at=None
            if accel or lt>=45:self.coast_at=None
            self.was_accel=False;self.stage='shift';return ZERO
        # A material speed loss in the same gear also ends the acceleration episode.
        # Recovering speed re-arms the climb even with the throttle held throughout.
        # Speed units are the game's observed magnitude, not a calibrated km/h reading.
        if g>0 and speed is not None:
            if self.high_speed is None:self.high_speed=speed
            if not self.speed_drop:
                self.high_speed=max(self.high_speed,speed)
                if self.high_speed-speed>=max(.7,.04*self.high_speed):
                    self.speed_drop=True;self.low_speed=speed;self.start=None;self.was_accel=False;self.cancel_chain();self.rise_seconds=None
            else:
                self.low_speed=min(self.low_speed,speed)
                if speed-self.low_speed>=max(.35,.015*self.low_speed):
                    self.speed_drop=False;self.high_speed=speed;self.start=None;self.was_accel=False
            if self.speed_drop:accel=False
        if not accel:
            self.kick_at=None
            self.start=None;self.age=0.;self.rise_seconds=None;self.cancel_chain()
            if g>0 and not self.speed_drop:self.high_speed=speed
        elif self.start is None or not self.was_accel:
            self.start=t;self.age=0.;self.count(g)
            self.climb_peak=None
            self.strong_fraction=self.fast_next if self.strong_climb else 0.
            if getattr(self,'calculated',False):
                self.body_settle=STRONG_SETTLE if self.strong_fraction>0 or (g==5 and not self.first_fifth_seen) else .35
                self.strong_fraction=0.
            self.fast_next=0.
            if g==5 and not self.first_fifth_seen:
                self.first_fifth_seen=True
                # Recommended includes a one-time fifth peak independently of fast-shift eligibility.
                if strength=='recommended' and not getattr(self,'calculated',False):self.strong_fraction=1.
            if g in GEARS and lt<45:self.start_turbulence(t,g)
            if (g in GEARS and not self.kick_block and not self.boost_blocks_climb
                    and ((self.stage=='shift' or (g==1 and self.launch_pending)) if getattr(self,'live_mode',False)
                         else t-self.last_kick>=KICK_GUARD)):
                self.kick_at=t;self.last_kick=t
            if g>0:self.launch_pending=False
            if g in GEARS and self.rise_seconds is None:self.rise_seconds=GEARS[g][2]
            self.chain_eligible=g>0 and lt<45 and not self.boost_blocks_climb
        else:self.age+=dt
        self.was_accel=accel
        # Resolve once per upshift. A launch may strengthen during the initial press.
        if getattr(self,'calculated',False) and accel and g in GEARS and self.kick_at is not None:
            age=t-self.kick_at
            if age==0 or (g==1 and age<KICK_TIME and rt>178):
                if age==0:
                    self.kick_scale=self.pedal.scale
                    self.reinforced=False
                peak=shift_peak(g)
                target=max(peak*self.kick_scale,self.shift_target(g,rt))
                self.reinforced=self.reinforced or target>peak*self.kick_scale+.01
                self.kick_scale=target/peak
                if self.strong_climb:
                    weight=smooth((rt/255-.70)/.25) if g==1 else self.response.weight
                    self.strong_fraction=max(self.strong_fraction,weight,self.full_weight(g,rt))
                    self.climb_peak=target
        if g==-1:
            if accel and moving and self.reverse_confirmed:
                a=self.age;l=10+30*smooth(a/2) if a<2 else 40-10*smooth((a-2)/.65);r=10;self.stage='reverse'
            elif moving and self.reverse_confirmed:l,r=3,1;self.stage='reverse coast'
            else:self.stage='idle';return ZERO
        elif accel:
            peak,side,normal_rise,hold=GEARS[g];rise=self.rise_seconds or normal_rise;a=self.age
            settle=STRONG_SETTLE if self.strong_fraction>0 else 0.
            # Convert to baseline-gain space so Recommended can mix independent peak and baseline strengths.
            peak_gain=CLIMB_GAIN[strength]/GAINS[strength]
            kick_top=KICK[g]*KICK_GAIN[strength]/.5/GAINS[strength]
            if getattr(self,"live_mode",False):kick_top=(self.climb_peak if self.climb_peak is not None else shift_peak(g))/GAINS[strength]
            high_l=side*peak_gain+(kick_top-side*peak_gain)*self.strong_fraction
            high_r=peak*peak_gain+(kick_top-peak*peak_gain)*self.strong_fraction
            if getattr(self,'dev_mix',False):
                high_l*=1.5
                high_r*=1.5
            # Recommended normal peaks blend down to the original Intended baseline too.
            if strength=='recommended' and settle==0:settle=.35
            dwell=REPEAT_HOLD if self.quiet else hold
            if a<rise-1e-8:
                p=smooth(a/rise);l=high_l*p;r=high_r*p;self.stage='climb'
            elif a<rise+settle-1e-8:
                self.stage='settle';u=smooth((a-rise)/settle);l=high_l*(1-u)+side*u;r=high_r*(1-u)+peak*u
            elif a<rise+settle+dwell-1e-8:
                self.stage='baseline'
                # Low gears steady; higher gears stay energized between peaks.
                l,r=(side,peak) if g<=2 else texture(t,side,peak,(max(1,side-1),peak-3))
            else:
                self.stage='calm';l,r=(1,1) if g<=2 else (1,2)
                u=smooth((a-rise-settle-dwell)/CALM_FADE)
                l=side*(1-u)+l*u;r=peak*(1-u)+r*u
        else:l,r=COAST[g];self.stage='coast'
        gain=GAINS[strength]*(.55 if cruise and self.quiet and g>0 and accel else 1.)
        l,r,_,_=scale((l,r,0,0),gain) if (self.strong_fraction>0 or strength=='recommended') and self.stage in ('climb','settle') else scale((round(l),round(r),0,0),gain)
        if g==-1 and accel and moving and self.reverse_confirmed:
            r=round((5 if phase(t) else 2)*MAIN_GAIN[strength])
            r=min(5,max(0,r))
        kick_main=0
        if accel and g in GEARS and self.kick_at is not None:
            ka=t-self.kick_at
            if ka<KICK_TIME+KICK_FADE-1e-9:
                u=smooth((ka-KICK_TIME)/KICK_FADE)
                kick=min(100,round(KICK[g]*KICK_GAIN[strength]/.5*(gain/GAINS[strength])))
                if getattr(self,"live_mode",False):kick=shift_peak(g)
                if ka==0 and not getattr(self,'calculated',False):
                    self.kick_scale=self.pedal.scale
                    self.reinforced=False
                accent=kick*self.kick_scale
                if getattr(self,'dev_mix',False):accent=2*round(accent)
                l=round(accent*(1-u)+l*u);r=round(accent*(1-u)+r*u)
                kick_main=round((round(29*kick/34) if getattr(self,"live_mode",False) else 29 if strength=="recommended" else main_level(35,strength))*(1-u))
            else:self.kick_at=None
        # Keep brief throttle releases unchanged; prolonged unbraked forward coast transfers motors.
        # Brake/stop/reverse do not inherit the transfer or turbulence tail.
        if g<1 or lt>=45:
            self.clear_aux();return (l,r,0,0)
        lm,rm=self.turbulence(t,g,accel,strength);sl,sr=(0,0) if getattr(self,"live_mode",False) else self.sustained_turbulence(t,g,rt,accel,strength);out=(l,r,max(lm,sl),max(rm,sr,kick_main))
        if not accel and rt<35 and moving:
            coast=self.coast_levels(t,g,(l,r,0,0),GAINS[strength]);return (coast[0],coast[1],max(coast[2],out[2]),max(coast[3],out[3]))
        self.coast_at=None
        return out
