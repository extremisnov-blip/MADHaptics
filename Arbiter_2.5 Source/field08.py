"""Optional basic strikes, isolated from the approved 07 engine."""
import re
from grand_design import Engine as Base, family, PROFILES, ZERO

BASIC='08 basic '
ORDINARY=re.compile(r'2h_attack_(?:sweep|heavy_smash)|attack_(?:starter_|low_starter_|low_|close_generic_|close_[1-5]_)?(?:light|heavy)|attack_close_3_gut_punch|fury_(?:starter|chain2_backfist)')
TRANSITION=re.compile(r'necksnap|execution|execute_grab|brutality|critical_kneeling|fury_(?:suplex|fireman|piledriver|throw|dropkick|clothesline)|shiv|disarm|armbreak|armbar|perfect_parry|parry_perf|counter_perfect|superman|stompkick')
class Engine(Base):
    def __init__(self,log):
        super().__init__(log)
        self.final_at=-1e9
        self.final_path=''
        self.basic_enabled=True
        self.pending_hit=None
        self.last_basic=self.weapon_cue=self.block_until=self.damage08=-1e9
        self.attack08=None
        self.wall_count=0
        self.wall_hit_at=-1e9
        self.barge_clock=-1.
        self.barge_used=False
        self.barge_hit_at=-1e9

    def barge_contact(self,t):
        if (self.barge_used or t-getattr(self,'barge_sample',-1e9)>.16 or not .20<=self.barge_clock<=.83
                or self.inside(t) or self.special(t) or t-self.damage08<.14):
            return False
        self.barge_used=True
        self.barge_hit_at=t
        self.clear_basic()
        self.pulse(t,'Grand · sprint barge',(100 if self.fury else 80,)*4,.07,.50,100)
        return True

    def contact_edge(self,t,amp):
        # Detect the raw edge even when the mixer is withholding native output.
        if amp<6554 or self.inside(t) or t-self.damage08<.14:return
        q=self.grand
        if not q:
            m=self.melee
            if m and m['hits']==1 and m['deadline']-2.30<=t<m['deadline']-1.50 and t-m.get('hit_at',t)>.18:
                m.setdefault('native_due',t+.085)
            elif not m:self.barge_contact(t)
            return
        f=q['family']
        if q['closed'] or not self._fresh(q,t) or t-q['last']>.20:return
        if f=='shiv' and '_into' in q['path']:return
        if f=='stomp' and 'species_due' in q:return
        if f=='dropkick':
            # The kick and the later bodyfall are distinct contacts.
            if not q['contact']:
                if -.10<=q['clock']-q['cue']<=.22:q.setdefault('kick_due',t+.085)
            elif max(.80,q['cue']+.15)<=q['clock']<=q['cue']+.80 and t-q['last_impact']>.12:
                q.setdefault('native_due',t+.085)
            return
        early,late,wait=(.24,.48,.035) if f=='disarm' else (.10,.32,.085)
        if q['clock']>=.12 and -early<=q['clock']-q['cue']<=late:
            if 'native_due' not in q:
                q['native_due']=t+wait
                self.say('Native final candidate',family=f,clock=q['clock'],due=q['native_due'])

    def clear_basic(self):
        self.pending_hit=None
        self.effects=[x for x in self.effects if not x[4].startswith(BASIC)]

    def set_basic(self,on):
        self.basic_enabled=bool(on)
        if not on:self.clear_basic()
        self.say('Basic hits setting',enabled=self.basic_enabled)

    def effect(self,t,name,duration,fn,priority,delay=0):
        if name in ('Melee Fury impact 2','Shotgun execution · closing animation','Grand · wall slam'):
            self.final_at=t+delay
            self.final_path=(self.grand or {}).get('path','')
        super().effect(t,name,duration,fn,priority,delay)

    def _close(self,t,why):
        q=self.grand
        if q and not q['closed']:self.final_at,self.final_path=t,q['path']
        super()._close(t,why)

    def _shiv_complete(self,t,reason):
        q=self.grand
        if q and not q['closed']:self.final_at,self.final_path=t,q['path']
        super()._shiv_complete(t,reason)

    def fury_followup(self,t,explicit=True):
        a=self.attack08
        return bool(explicit and a and self.final_at+.20<=a[0]<=t and t-a[0]<.16
                    and (self.fury or 'fury_' in a[1]) and t<self.final_at+.5
                    and (not self.grand or self.grand['closed']))

    def recovery(self,t):
        q=self.grand
        return (self.final_at+.5<=t and
                ((not q and t<self.final_at+1.1) or (q and q['closed'] and q['path']==self.final_path and q['last_impact']==self.final_at)))

    def protected(self,t,explicit=True):
        if t<self.final_at+.5 and not self.fury_followup(t,explicit):return True
        if explicit and (self.recovery(t) or self.fury_followup(t)) and not (self.shield or self.seq or self.long_move or self.clock_limb or self.disarm or
                (self.melee and self.melee['hits']<2)):
            return self.inside(t) or t-self.damage08<.14 or t<self.block_until
        return bool(self.grand or self.authored_claim(t) or t<self.block_until or
                    self.inside(t) or t-self.damage08<.14 or
                    any(start<=t<start+duration and name.startswith(('Grand ·','Melee ','Shotgun execution'))
                        for start,duration,_,_,name in self.effects))

    def anim(self,row,t):
        super().anim(row,t)
        paths=row.get('clip_paths') or []
        w=row.get('weight',1)
        if not isinstance(w,(int,float)) or w<.025:return
        for raw in paths:
            p=raw.lower().replace('\\','/')
            if '/mmax/combat/' not in p:continue
            n=p.rsplit('/',1)[-1]
            f=family(p)
            if f=='barge' and w>=.15:
                c=row.get('clock_s')
                if isinstance(c,(float,int)):
                    if c<self.barge_clock-.15 or t-getattr(self,'barge_sample',-1e9)>.45:
                        self.barge_used=False
                    self.barge_clock=c
                    self.barge_sample=t
            if not self.basic_enabled:continue
            # Grand deliberately declines these chain clips in Fury.
            if self.fury and f in ('chain','chain_rise'):f=None
            if f=='wall_end' and not self.grand:f=None
            if (f and f not in ('evade','barge')) or TRANSITION.search(n):
                if (t<self.final_at+1.1 or self.recovery(t)) and (p==self.final_path or
                        p.replace('_heavy_end.ban','_heavy_start.ban')==self.final_path or
                        'attack_shotgun_execute_grab_end' in n) and not (self.grand and not self.grand['closed']):
                    continue
                self.block_until=t+.115
                self.attack08=None
                self.clear_basic()
                return
            if w>=.15 and len(paths)==1 and '_into' not in n and ORDINARY.search(n) and 'breakage' not in n:
                self.attack08=(t,n,row.get('clock_s',0))

    def event(self,row,t):
        before=self.melee
        hits=before['hits'] if before else 0
        super().event(row,t)
        if before and before is self.melee and before['hits']>hits:
            before['hit_at']=t
        typ=row.get('type')
        if typ=='combat_move' and str(row.get('id')) in ('0','1','14') and hasattr(self,'special') and self.barge_contact(t):return
        name=str(row.get('name','')).lower()
        cid=str(row.get('id')) if typ=='combat_move' else ''
        if cid in ('17','18','28','34') or name=='ply.on.damage':self.wall_count=0
        if cid in ('17','18'):
            self.weapon_cue=t
            self.clear_basic()
            return
        if name=='ply.on.damage' or cid in ('28','34'):
            self.attack08=None
            self.clear_basic()
            if name=='ply.on.damage':self.damage08=t
            return
        if not self.basic_enabled or t-self.barge_hit_at<.3:return
        a=self.attack08
        clip=a[1] if a and 0<=t-a[0]<.16 else ''
        weapon='2h_attack_' in clip
        direct=cid in ('0','1','4','5','6','7','8','23','24')
        fury=cid=='14' and ('fury_starter' in clip or 'fury_chain2_backfist' in clip)
        shake=typ=='game_event' and name in ('ply.camera.shake.light','ply.camera.shake.medium',
                                             'ply.camera.shake.heavy','ply.camera.shake.critical')
        secondary=bool(clip and shake and isinstance(a[2],(int,float)) and a[2]>=.09)
        if not (direct or fury or secondary):return
        if self.protected(t,direct or fury) or t-max(self.last_basic,self.weapon_cue,self.weapon_chain_at,self.ground_issued_at)<.135:
            self.say('Basic contact withheld',source=cid or name,clip=clip,
                     reason='protected' if self.protected(t) else 'recent contact',
                     family=(self.grand or {}).get('family'))
            return
        if weapon and 'heavy_smash' in clip and self.heavy_ground and not self.heavy_ground['used']:
            # Let the existing authored ground fallback resolve this contact.
            return
        heavy=cid in ('1','24') or 'heavy' in clip
        rank=2 if direct or fury else 1
        old=self.pending_hit
        if old and old['rank']>=rank:return
        delay=.085 if weapon else (.016 if rank==2 else .060)
        wall=cid in ('23','24') and t-self.wall_seen<.55
        self.pending_hit=dict(wall=wall,rank=rank,heavy=heavy,clip=clip,source=cid or name,
                              due=t+delay,at=t,weapon=weapon)

    def tick(self,t):
        super().tick(t)
        if not self.basic_enabled:return
        if self.protected(t,not self.pending_hit or self.pending_hit['rank']==2):
            if self.pending_hit or t-self.last_basic<.23:
                if self.last_basic>self.final_at+.19 and t<self.final_at+.5 and not (self.grand and not self.grand['closed']):
                    self.pending_hit=None
                else:self.clear_basic()
            return
        h=self.pending_hit
        if not h or t<h['due']:return
        self.pending_hit=None
        if t-h['at']>.16 or t-max(self.weapon_cue,self.weapon_chain_at,self.ground_issued_at)<.135:return
        self.clear_basic()
        self.last_basic=t
        if h['wall']:
            self.wall_count=min(3,self.wall_count+1) if t-self.wall_hit_at<1.25 else 1
            self.wall_hit_at=t
            strength=(70,85,100)[self.wall_count-1]
            self.pulse(t,BASIC+'wall',(strength,)*4,.07,.50,90)
            return
        self.wall_count=0
        segs=PROFILES['ply.camera.shake.light'][2]
        if h['heavy']:segs=((55,0,0,18,80),(110,0,0,65,14),(45,0,0,20,0))
        def sample(age):
            ms=age*1000
            for length,*values in segs:
                if ms<length:return tuple(values)
                ms-=length
            return ZERO
        self.effect(t,BASIC+('heavy' if h['heavy'] else 'light'),sum(s[0] for s in segs)/1000,sample,101 if h["rank"]==2 and (self.recovery(t) or self.fury_followup(t)) and (self.grand or t-self.final_at<1.1) else 64)
        self.say('Basic contact accepted',source=h['source'],clip=h['clip'],heavy=h['heavy'],
                 weapon_fallback=h['weapon'],wait_ms=round((t-h['at'])*1000))
