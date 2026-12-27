"""On-foot reload markers from MaxObserver/clips.csv, seconds from clip start."""
import re
CLIP=re.compile(r'sk012_mmax_arb_cu_attack_shotgun_reload(?:_sgunv([1-5]))?_(start|end)')
MARKERS=((.46667,1.36667),(1.23333,1.83333,2.13333),(.43333,1.36667),(.53333,1.46667),(.43333,1.36667),(.43333,1.36667))
ZERO=(0,)*4
class Reload:
    def __init__(self):
        self.last=-1e9
        self.phase=None
        self.fired=set()
        self.at=-1e9
        self.kind=''
        self.clock=0
    def fire(self,key,t):
        if key in self.fired:return
        self.fired.add(key)
        self.at=t
        self.kind=key
    def pose(self,key,clock,t):
        m=CLIP.fullmatch(key)
        if not m or t<self.last or not 0<=clock<15:return
        phase=m[2]
        if phase=='start' and self.phase=='end' and t-self.last<.25 and clock>.2:return
        if t-self.last>.35 or (phase=='start' and (self.phase=='end' or clock<.2 and self.clock>.7)):
            self.__init__()
        if self.phase!=phase:self.clock=0
        self.last=t
        self.phase=phase
        self.clock=max(clock,self.clock)
        if phase=='end':
            if clock<.22:self.fire('close',t)
            return
        self.times=MARKERS[int(m[1] or 0)]
        for i,point in enumerate(self.times):
            if 0<=clock-point<=.18:self.fire('open' if not i else 'shell'+str(i),t)
    def cue(self,n,t):
        if self.phase!='start' or not 0<=t-self.last<.22:return
        c=self.clock+t-self.last
        if 'close' in self.fired:return
        if n in ('sig.shotgun.open','fr_sig_shotgun_v01_reload_open_01','fr_sig_shotgun_v01_reload_open_02'):
            self.fire('open',t)
        elif n in ('plr_reload_end','plr_global_shotgun_reload_end','fr_sig_shotgun_v01_reload_close_01','fr_sig_shotgun_v01_reload_close_02'):
            if c>=self.times[-1]-.05:self.fire('close',t)
        elif n in ('sig.shotgun.load.bullet','plr_reload_shell','plr_global_shotgun_reload_shell','fr_sig_shotgun_v01_reload_shell_01','fr_sig_shotgun_v01_reload_shell_02'):
            i=min(range(1,len(self.times)),key=lambda j:abs(c-self.times[j]))
            if abs(c-self.times[i])<.25:self.fire('shell'+str(i),t)
    def sample(self,t):
        a=t-self.at
        if a<0:return ZERO
        if self.kind.startswith('shell') and a<.10:
            return (0,0,45 if a<.045 else 30 if a<.07 or a>=.082 else 0,0)
        if self.kind in ('open','close') and a<.065:return (35,35,0,0)
        return ZERO
