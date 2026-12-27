"""Isolated Max-only combat sequences. Time is monotonic seconds, output LT RT L R."""
import re

GIMP='sk012_mmax_fby_cu_parry_gimp_start'
SHIV='sk012_mmax_fby_ca_combat_shiv_king_critical_stand_front'
DOG={SHIV,SHIV+'_into',*('sk012_mmax_fby_cu_combat_special_kill_topdog_'+s for s in ('front','rear'))}
FERAL=re.compile(r'feral\d*_hit_(?:back|front)_heavy')
ZERO=(0,0,0,0)

class Arena:
    def __init__(self,enabled=True,counter='full'):
        self.enabled=enabled
        self.gain={'off':0,'50%':.5,'75%':.75}.get(counter,1)
        self.dog=None
        self.catch=self.land=self.ground=self.hit=self.roll=self.close=self.seen=-1e9
        self.last_clip=''
        self.last_gimp=-1e9

    def interrupt(self):
        self.dog=None
        self.catch=self.land=self.close=-1e9

    def anim(self,row,t):
        paths=row.get('clip_paths') or ()
        names={p.lower().replace('\\','/').split('/')[-1].removesuffix('.ban') for p in paths}
        clock=row.get('clock_s') or 0
        dur=row.get('duration_s') or 0
        if GIMP in names and self.gain and row.get('weight',1)>=.03:
            if clock<.32 and t-self.last_gimp>.45 and t-self.catch>1:
                self.catch=t
                self.land=self.ground=self.hit=self.roll=-1e9
            # A stale end-of-clip sample must not consume the next opening.
            if clock<.32:self.last_gimp=t
        candidates=names & DOG
        if not self.enabled or not candidates:return False
        clip=sorted(candidates)[0]
        if row.get('weight',1)>=.03 and dur>0:
            active=self.dog
            transition=self.last_clip==SHIV+'_into' and clip==SHIV and t-self.seen<.45
            if active and active['clip']==SHIV and clip==SHIV+'_into':return True
            if (t-self.seen>.45 or clip!=self.last_clip) and clock<.5:
                if not (transition and active):
                    self.interrupt()
                    self.dog=dict(start=t,hum=None,spike=-1e9)
            self.seen=t
            self.last_clip=clip
            if self.dog:
                self.dog.update(clip=clip,clock=clock,dur=dur,last=t)
        # Don't pass the same King shiv to the ordinary shiv detector.
        return True

    def live(self,t):
        q=self.dog
        if q and (t-q['last']>.32 or (q['clip']!=SHIV+'_into' and
                  q['clock']+t-q['last']>=q['dur'])):
            self.dog=None
        return self.dog

    def audio(self,n,t):
        if .20<=t-self.catch<=2 and self.land<self.catch:
            if 'body_ground_impact' in n:self.ground=t
            if FERAL.search(n):self.hit=t
            if 'foley_bodyroll' in n:self.roll=t
            if t-self.ground<=.085 and t-max(self.hit,self.roll)<=.085:
                self.land=t
        q=self.live(t)
        if not q:return
        if any(x in n for x in ('footstep','rattle','taunt','dialogue','excl_','idle','ambient')):return
        impact=('killmove_topdog' in n or 'topdog_killmove' in n or
                ('topdog' in n and any(x in n for x in ('slam','smash','hit','impact','stab','shiv'))) or
                any(x in n for x in ('plr_parry_impact','npc_addons_foley_impact','body_ground_impact',
                                     'knife_stab','knife_npc_hit_stab','shiv_stab','shiv_impact','knife_impact','knife_hit','shiv_hit','bonecrack')))
        if q['hum'] is None and (impact or n.startswith(('plr_charge','plr_attack','plr_woosh','knife_woosh','plr_shotgun_draw'))):
            q['hum']=t
        if impact and t-q['spike']>=.105:q['spike']=t

    def native(self,t):
        q=self.live(t)
        if q and q['clip']!=SHIV+'_into' and q['clock']+t-q['last']>=.72*q['dur']:
            self.dog=None
            self.close=t

    def sample(self,t):
        if 0<=t-self.close<.12:return (100,100,100,100)
        q=self.live(t)
        if q:
            if t-q['start']<.06:return (80,80,80,80)
            if t-q['spike']<.07:return (75,75,85,85)
            if q['hum'] is None:return ZERO
            # Independent decay. Compress only the last part if the clip ends early.
            v=max(0,5-(t-q['hum']))
            if q['clip']!=SHIV+'_into':
                v*=min(1,max(0,(q['dur']-q['clock']-t+q['last'])/.25))
            return (round(v),round(v),0,0)
        if 0<=t-self.land<.08:v=(0,0,90,90)
        elif 0<=t-self.catch<.06:v=(100,100,0,100)
        elif 0<=t-self.catch<.46:v=(5,5,0,0)
        else:return None
        return tuple(round(x*self.gain) for x in v)
