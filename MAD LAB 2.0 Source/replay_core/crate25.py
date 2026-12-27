"""Max's low-object interaction. Use clip clocks when kick audio is absent."""
import strikes

PREFIX='sk012_mmax_fby_gn_stomp_low_object_'
WOOD=('physics_wood_crash','lave_impact_woodfence_big_')
NEVER=-1e9

class Crate:
    def __init__(self):
        self.phase=None
        self.last=self.at=self.cue=NEVER
        self.clock=0
        self.fired=False
        self.power=0

    def pose(self,key,c,t):
        stage=key[len(PREFIX):]
        if stage=='abort':
            self.__init__()
            return
        if stage not in ('into','loop','end') or t<self.last:return
        fresh=t-self.last>.45
        if not fresh and self.phase!=stage and ('into','loop','end').index(stage)<('into','loop','end').index(self.phase):return
        if fresh or stage!=self.phase or (stage=='loop' and c<.21 and self.clock>.52):
            self.phase=stage
            self.fired=False
        self.last=t
        self.clock=c
        # Kick samples may precede their matching animation update by a few frames.
        marker=.74 if stage=='end' else .56
        if (marker<=c<=marker+.21 or
            (self.cue_phase_match(stage,t) and c>=.32)):
            self.strike(t)

    def cue_phase_match(self,stage,t):
        return 0<=t-self.cue<.12 and self.cue_phase==stage

    def audio(self,n,t):
        n=n.removeprefix('snd_')
        if n.startswith('plr_kick_wooden_crate_'):
            stage=n.rsplit('_',1)[1]
            if stage=='abort':
                self.__init__()
                return
        elif n.startswith(WOOD):stage='end'
        elif n.startswith('unified_interactions_kick_wood_crate'):stage=self.phase
        else:return
        if stage is None:return
        self.cue=t
        self.cue_phase=stage
        if stage==self.phase and 0<=t-self.last<.22 and self.clock>=.32:
            self.strike(t)

    def strike(self,t):
        if self.fired or t-self.at<.24:return
        self.fired=True
        self.at=t
        self.power={'into':20,'loop':25,'end':35}[self.phase]

    def sample(self,t):
        if 0<=t-self.at<.57:
            return tuple(round(v*self.power/100) for v in strikes.shape(3,t-self.at))
