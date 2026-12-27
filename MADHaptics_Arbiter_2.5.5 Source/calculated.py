"""Arbiter 2.5 monitoring and interaction feedback. All levels are percentages."""
import strikes
from crate25 import Crate, PREFIX, WOOD
from food25 import Food
from reload25 import Reload
import time, json, zipfile, re, math
from collections import Counter
from stealth_trial import Stealth,interesting

ZERO=(0,0,0,0)
NEVER=-1e12
PAIR=('cruise_speed_oneshot','speed_wind_extra')
def wanted_audio(n):
    return n.removeprefix('snd_').startswith(WOOD+('plr_kick_wooden_crate_', 'unified_interactions_kick_wood_crate')) or interesting(n) or "reload" in n or n in ("sig.shotgun.open","sig.shotgun.load.bullet") or any(k in n for k in ('balloon','winch','shotgun_smash','weapon_smash','boost','cruise','speed_wind','eng_start','eng_stop','engine_start','engine_stop'))
def curve(x,points):
    for (a,u),(b,v) in zip(points,points[1:]):
        if a<=x<=b:return u+(v-u)*(x-a)/(b-a)
    return 0

class Lab:
    def __init__(self):
        self.start=None
        self.trace=bytearray()
        self.count=Counter()
        self.full=False
        self.last={}
        self.vehicle=None
        self.reset()
        self.lt=self.rt=0
        self.padtime=self.hit=self.arm=self.sound=self.tap=self.motion=self.release=NEVER
        self.direction=self.level=self.tail=self.old=0
        self.stealth=Stealth()
        self.food=Food()
        self.reload=Reload()
        self.reload_enabled=self.food_enabled=True
        self.engine_audio=NEVER
        self.crate=Crate()
        self.crate_enabled=True
        self.chain=0
        self.arm_clip=None
        self.arm_clock=0
        self.clips={}
        self.seen={}
        self.sampled=NEVER
        self.previous=None

    def reset(self):
        self.data={}
        self.shift=NEVER
        self.audio={}
        self.cruise=False
        self.slope=None

    def note(self,t,kind,**fields):
        if self.full:return
        if self.start is None:self.start=t
        row=(json.dumps(dict(ms=round(1000*(t-self.start)),kind=kind,**fields),separators=(',',':'),default=str)+'\n').encode()
        if t-self.start>3600 or len(self.trace)+len(row)>48_000_000:
            self.full=True
            return
        self.trace.extend(row)
        self.count[kind]+=1

    def save(self,path,drops):
        path.mkdir(parents=True,exist_ok=True)
        fn=path/(time.strftime('Arbiter25_%Y%m%d_%H%M%S_')+str(time.time_ns()%1000000)+'.zip')
        with zipfile.ZipFile(fn,'x',zipfile.ZIP_DEFLATED) as z:
            z.writestr('trace.jsonl',self.trace)
            z.writestr('summary.json',json.dumps(dict(version="2.5.5",counts=self.count,limit_reached=self.full,queue_drops=drops,order=['LT','RT','left','right'],driving=getattr(self,"preset","unknown")),indent=2))
        return fn

    def pad(self,s,t):
        self.padtime=t
        buttons=sorted(k for k,v in ((s or {}).get('buttons') or {}).items() if v)
        if buttons!=getattr(self,'buttons',[]):
            self.note(t,'buttons',down=buttons)
            self.buttons=buttons
        self.lt,self.rt=[(s or {}).get(k,0) for k in ('lt','rt')]

    def fresh(self,k,t):
        v,at=self.data.get(k,(None,NEVER))
        return v if t-at<=.25 else None

    def qualify(self,t):
        g=self.fresh('gear',t)
        if g!=5 or self.fresh('speed',t)==0:
            if self.cruise:self.note(t,'cruise_end',gear=g)
            self.cruise=False
            self.shift=NEVER
        elif not self.cruise and t-self.shift<=.22:
            a,b=[self.audio.get(k,NEVER) for k in PAIR]
            if abs(a-b)<=.08 and min(a,b)>=self.shift-.12 and t-min(a,b)<=.22:
                self.cruise=True
                self.note(t,'cruise_pair',speed=self.fresh('speed',t),delta_ms=round((a-self.shift)*1000))
                self.shift=NEVER

    def observe(self,r,t,now,wall=None):
        n=str(r.get('name') or '').lower().replace(chr(92),'/').split('/')[-1].removesuffix('.wav').removesuffix('.mp3')
        typ=r.get('type')
        d=r.get('details') or {}
        utc=r.get('call_utc_ms') or r.get('agent_utc_ms') or r.get('utc_ms')
        if n in ('arbiter_vehicle_state','player_vehicle_speed'):
            k='speed' if n=='player_vehicle_speed' else d.get('state')
            v=d.get('value')
            if not isinstance(v,(float,int)) or not math.isfinite(v) or not k:return
            if self.vehicle!=d.get('vehicle'):
                self.reset()
                self.vehicle=d.get('vehicle')
                self.note(t,'vehicle',utc=utc)
            prev=self.fresh(k,t)
            if k=='gear' and prev==4 and v==5:self.shift=t
            if k=='speed':
                dt=t-self.data.get(k,(0,NEVER))[1]
                self.slope=round((v-prev)/dt,3) if prev is not None and dt>.02 else None
            self.data[k]=(v,t)
            if k in ('gear','boost','engine_running','contact_candidate') and v!=prev:
                self.note(t,'edge',name=k,value=v,utc=utc)
            self.qualify(t)
            return
        if typ in ('audio_playback','field_audio'):
            if not wanted_audio(n):return
            age=(time.time()*1000 if wall is None else wall)-utc if isinstance(utc,(int,float)) else None
            ok=r.get('result')==0 and not r.get('paused') and now-t<.2 and (age is None or -50<=age<=300)
            self.note(t,'audio',name=n,utc=utc,valid=ok)
            if not ok:return
            if self.crate_enabled:self.crate.audio(n,t)
            if self.reload_enabled:self.reload.cue(n.removeprefix('snd_'),t)
            if n=='eng_start':self.engine_audio=t
            if interesting(n):self.stealth.cue(n,t,self.note)
            if n in PAIR:
                self.audio[n]=t
                self.qualify(t)
            if re.fullmatch(r'(?:(?:snd_)?plr_(?:weapon|shotgun)_smash|snd_(?:weapon|shotgun)_smash_(?:0[123]|open_01))',n):
                self.sound=t
                self.check_hit(t)
        elif typ=='animation_playback' and now-t<.2:
            for p in r.get('clip_paths') or ():
                p=p.lower()
                if '/mmax/' not in p:continue
                key=p.split('/')[-1].removesuffix('.ban')
                if key.startswith(PREFIX):
                    if self.crate_enabled and (r.get('weight',1) or 0)>=.025:self.crate.pose(key,float(r.get('clock_s') or 0),t)
                    continue
                if not any(x in key for x in ('shotgun_reload','interact_eat_','balloon','shotgun_smash','weapon_smash','attack_stealth_','get_in','get_out','enter_car','exit_car','ignition')):continue
                clock=float(r.get('clock_s') or 0)
                if t-self.last.get(key,NEVER)>.15:
                    self.note(t,'clip',name=key,clock=clock,weight=r.get('weight'),utc=utc)
                    self.last[key]=t
                if (r.get('weight',1) or 0)<.1:continue
                k=key.removeprefix('sk012_mmax_fby_wi_')
                if self.food_enabled:self.food.pose(key,clock,t)
                if self.reload_enabled:self.reload.pose(key,clock,t)
                self.stealth.pose(key,t,self.note,float(r.get('duration_s') or 0),clock)
                if re.fullmatch(r'(?:(?:shotgun|weapon)_smash_lever_(?:enter|action|exit|exit_fail)|shotgun_smash_(?:lever_high_(?:enter|action|exit)|bunker_(?:start|loop|end)))',k):
                    self.arm_clip,self.arm_clock=k,clock
                    self.arm=t
                    self.check_hit(t)
                if k.startswith('balloon_get_'):
                    side='in' if k=='balloon_get_in' else 'out'
                    if t-self.seen.get(side,NEVER)>.7 and 0<=clock<=.65:
                        self.tap=t+max(0,.5-clock)
                        self.note(t,'tap_scheduled',side=side,delay=self.tap-t)
                    self.seen[side]=t
                if k.startswith('balloon_burner_'):
                    mode=k.split('_')[2]
                    if mode in ('inflate','deflate','idle') and not k.endswith('idle_add'):
                        self.clips[k]=(t,r.get('weight',1),{'inflate':1,'deflate':-1,'idle':0}[mode])
        elif typ=='graph_output' and d.get('vehicle_match') and t-self.last.get(n,NEVER)>.1:
            self.last[n]=t
            self.note(t,'graph',name=n,utc=utc)
        elif any(x in n for x in ('boost','engine_start','balloon','cruise','shiftgear','vantage')):
            self.note(t,'signal',name=n,utc=utc)
        elif typ=='native_request':
            if now-t<.19:self.stealth.native(t,max(r.get('left',0),r.get('right',0)),self.note)
            if t-self.last.get('native',NEVER)<=.04:return
            self.last['native']=t
            self.note(t,'native',left=r.get('left'),right=r.get('right'),utc=r.get('ms',utc))

    def check_hit(self,t):
        count=strikes.strike(self.chain,t-self.hit)
        if t-self.arm<=.24 and t-self.sound<=.08 and count:
            self.chain=count
            self.hit=t
            self.sound=NEVER
            markers={'weapon_smash_lever_enter':(.43333,), 'weapon_smash_lever_action':(.80,), 'shotgun_smash_lever_enter':(.76667,), 'shotgun_smash_lever_exit':(.60,),
                     'shotgun_smash_lever_action':(.53333,),
                     'shotgun_smash_bunker_loop':(0,.06667),
                     'shotgun_smash_bunker_end':(.06667,.93333)}.get(self.arm_clip,())
            offset=min((self.arm_clock-x for x in markers),key=abs,default=None)
            self.note(t,'smash_hit',strength=strikes.strength(self.chain),clip=self.arm_clip,clock=self.arm_clock,nearest_marker_delta_s=offset)

    def effects(self,t,blocked=False):
        if blocked:
            if self.crate_enabled and self.crate.phase:self.crate=Crate()
            self.food.kind=0
            if self.reload.phase:self.reload=Reload()
            self.hit=self.tap=self.arm=self.sound=self.release=NEVER
            self.clips.clear()
            self.direction=self.level=0
            return ZERO
        reload_fx=self.reload.sample(t) if self.reload_enabled else ZERO
        if any(reload_fx):return reload_fx
        meal=self.food.sample(t) if self.food_enabled else ZERO
        if any(meal):return meal
        crate=self.crate.sample(t) if self.crate_enabled else None
        if crate and any(crate):return crate
        if 0<=t-self.hit<.57:
            return strikes.shape(self.chain,t-self.hit)
        if 0<=t-self.tap<.105:
            a=curve(t-self.tap,[(0,0),(.023,1),(.105,0)])
            return (0,0,7*a,12*a)
        direction=0
        # Idle additive overlays play even during full ascent. Only base poses vote.
        # Trigger pressure cannot choose direction during a blend.
        if self.clips:
            newest=max(v[0] for v in self.clips.values())
            if t-newest<.18 and t-self.padtime<.12 and max(self.lt,self.rt)>=30:
                scores={1:0,-1:0,0:0}
                for stamp,weight,mode in self.clips.values():
                    if newest-stamp<=.065:
                        scores[mode]=max(scores[mode],weight)
                best=max(scores,key=scores.get)
                if scores[best]>=.35:
                    if self.direction and scores[self.direction]>=scores[best]-.12:
                        direction=self.direction
                    elif scores[best]>max(v for k,v in scores.items() if k!=best):
                        direction=best
        if direction!=self.direction:
            self.note(t,'balloon_motion',direction=direction)
            if direction:self.motion=t
            else:self.release,self.old,self.tail=t,self.direction,self.level
            self.direction=direction
        if direction:
            age=t-self.motion
            self.level=5 if age>.29 else curve(age,[(0,0),(.10,10),(.29,5)])
        else:
            direction=self.old
            self.level=curve(t-self.release,[(0,self.tail),(.14,min(2,self.tail)),(.21,0)])
        return (self.level,0,0,0) if direction==-1 else (0,self.level,0,0)

    def frame(self,t,e,out,fx):
        if self.full or t-self.sampled<.05:return
        self.sampled=t
        self.qualify(t)
        live={k:round(v,4) for k,(v,at) in self.data.items() if t-at<=.25}
        drive=e.drive
        tx=drive.drive_texture
        self.preset=('intended2' if drive.calculated else 'intended') if drive.new_driving else 'legacy'
        road=drive.live
        state=(e.position,drive.driving,tx.stage,tx.boost_status,getattr(drive,'roar_source',None),getattr(drive,'last_wake',None))
        if state!=self.previous:
            self.note(t,'baseline',position=state[0],driving=state[1],stage=state[2],boost=state[3],roar=state[4],wake=state[5] if isinstance(state[5],(float,int)) and math.isfinite(state[5]) else None)
            self.previous=state
        # Independent hypotheses. Preserve raw values for re-fitting on replay.
        rpm=live.get('rpm')
        demand=live.get('accelerator')
        load=live.get('load')
        climb=None
        if drive.driving and None not in (rpm,demand,load) and live.get('gear',0)>0:
            clamp=lambda v:max(0,min(v,1))
            climb=round(clamp(demand)*(.25+.75*clamp(rpm)**1.5)*(.65+.35*clamp(load)),3)
        self.note(t,'frame',cap=road.cap,wind=round(road.wind,3),qualified_s=round(road.qualified,3),cruising=round(road.cruise,3),source=road.mode,climb_index=climb,utc=round(time.time()*1000),data=live,pad=[self.lt,self.rt] if t-self.padtime<.12 else None,
                  dv_dt=self.slope if 'speed' in live else None,cruise=self.cruise,
                  sustained=tx.sustained_amount,selected=getattr(e,"approved_names",[]),base_priority=getattr(e,"approved_base_priority",0),requested=out,trial=list(map(round,fx)))
