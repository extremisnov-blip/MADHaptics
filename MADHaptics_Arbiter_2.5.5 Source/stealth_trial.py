"""Private animation scope. No mutation of combat state, timers or effect queues."""
import re,math
ZERO=(0,0,0,0)
COLD=-1e9
POSE=re.compile(r'sk012_mmax_fby_cu_attack_stealth_(strangle|vehicle_headslam(?:_r)?)_(into|start|end)$')

def interesting(n):
    return any(x in n for x in ('shiv','knife','neckbreak','necksnap','neck_snap','bonebreak','strangle','headslam','silent_kill'))

class Stealth:
    def __init__(self):
        self.last=self.jolt=self.snap=self.start=COLD
        self.group=self.phase=None
        self.closed=False
        self.enabled=True
        self.raw_high=False
    def pose(self,key,t,note,duration=0,clock=0):
        match=POSE.fullmatch(key)
        if not match:return
        group,phase=match.groups()
        self.note=note
        if group=='strangle' and not self.enabled:return
        if group!=self.group or t-self.last>.32 or (self.phase=='end' and phase=='into' and t-self.snap>.52):
            self.start=t-min(2.,max(0.,clock)) if phase!="end" else t
            self.rise=max(.2,duration*.65) if duration>0 else 1.5
            self.closed=False
            self.jolt=self.snap=COLD
        if (group,phase)!=(self.group,self.phase) or t-self.last>.32:
            note(t,'stealth_pose',name=key)
        self.last=t
        self.group,self.phase=group,phase
    def finish(self,t,note,name):
        if self.closed:return
        self.snap=t
        self.closed=True
        note(t,'stealth_snap',name=name)

    def native(self,t,peak,note):
        rising=peak>=6554 and not self.raw_high
        self.raw_high=peak>=6554
        if (rising and self.enabled and self.group=='strangle' and 0<=t-self.last<.19
                and 1.65<=t-self.start<=2.10):
            self.finish(t,note,'native contact')

    def cue(self,n,t,note):
        if t-self.last>.24 or self.closed:return
        if self.group=='strangle' and not self.enabled:return
        if self.group=='strangle' and n.removeprefix('snd_')=='foley_spec_att_strangle_back_end_neckbreak':
            self.finish(t,note,n)
        elif t-self.jolt>=.1 and not n.startswith('excl_') and (
                ('shiv' in n or 'knife' in n) and any(x in n for x in ('hit','stab','slice','givehit'))
                or self.group.startswith('vehicle_headslam') and 'headslam' in n and 'impact' in n):
            self.jolt=t
            note(t,'stealth_contact',name=n)
    def sample(self,t,engine):
        if self.group=='strangle' and not self.enabled:return ZERO
        if self.group=='strangle' and not self.closed and t-self.start>=2 and 0<=t-self.last<.19:
            self.finish(t,self.note,'timer')
        a=t-self.snap
        if 0<=a<.515:
            from combat_cues import execution_finish
            return engine.td(execution_finish(a,.430))
        a=t-self.jolt
        if 0<=a<.105:
            u=1 if a<.028 else .5 if a<.045 else 1 if a<.075 else max(0,1-(a-.075)/.03)
            return tuple(round(v*u) for v in engine.td((38,38,100,100)))
        if self.group and self.group!='strangle' and t-self.last<.19:
            resume=max(self.start+.10,self.jolt+.15)
            v=round(5*min(1,max(0,(t-resume)/.12)))
            return (v,v,0,0)
        if self.group=='strangle' and not self.closed and t-self.last<.19:
            pressure=round(5+5*min(1,max(0,t-self.start)/1.5))
            return (pressure,pressure,0,0)
        return ZERO
