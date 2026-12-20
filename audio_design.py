"""Isolated audio test. Old signals remain context/diagnostics, not ordinary jump/retract triggers."""
import json,re,math
from pathlib import Path
from design import Engine as Base, ZERO, cl, kind
CAT=json.loads((Path(__file__).parent/'MaxObserver'/'audio_targets.json').read_text())
NAMES=set(CAT['names']); LEAVES={n.rsplit('/',1)[-1] for n in NAMES}
def identity(name):
    n=str(name or '').lower().replace('\\','/').strip().removesuffix('.wav').removesuffix('.mp3'); leaf=n.rsplit('/',1)[-1]
    if '/npc/' in '/'+n.lstrip('/') or re.search(r'(^|_)npc(_|$)',leaf):return None,False,leaf
    if n not in NAMES and leaf not in LEAVES:return None,False,leaf
    player=('/player/' in '/'+n.lstrip('/') or bool(re.search(r'(^|_)(plr|player|max)(_|$)',leaf)))
    if 'jump' in leaf and 'land' in leaf and not leaf.startswith('excl_'):return 'landing',player,leaf
    if 'jump' in leaf and 'up' in leaf:return 'launch',player,leaf
    if re.fullmatch(r'(?:harpoon_(?:back(?:_0[12])?|retract_addon_0[1-7]|detach_[12]|detach_flesh_1|hit_(?:flesh|metal)_detach))',leaf):return 'retract',player,leaf
    if ('drink' in leaf or 'cantine_interrupt' in leaf) and player:
        if any(x in leaf for x in ('stop','interrupt','end')):return 'drink_end',player,leaf
        if 'loop' in leaf:return 'drink_loop',player,leaf
        if 'start' in leaf:return 'drink_start',player,leaf
    return None,player,leaf
class Engine(Base):
    def __init__(self,log):
        super().__init__(log);self.audio_jump_at=-1e9;self.pending_land=None;self.fall_at=-1e9;self.fall_heartbeat=None;self.combat_drink_at=-1e9;self.relaxed_drink_at=-1e9;self.audio_drink=False;self.drink_audio_at=-1e9;self.retract_shadow_at=-1e9;self.audio_retract_at=-1e9;self.last_drink_stop=-1e9;self.pending_drink=None
    def effect(self,t,name,duration,fn,priority,delay=0):
        if name.startswith(('Audio jump','Audio retract','Non-damaging landing','Rolling landing')):super().effect(t,name,duration,fn,priority,delay)
    def jump_pulse(self,t,reason,confirmed=False):
        # Only preserved named fall animations and new audio anchors may produce output.
        if not reason.startswith(('Non-damaging landing','Audio jump')):return False
        return super().jump_pulse(t,reason,confirmed)
    def landing_cue(self,t,reason):pass
    def jump_end(self,t,key,reason):self.jump=None
    def fingerprint_jump(self,*a):pass
    def jump_fallback_tick(self,t):self.jump_trial=None;self.unknown_jump=None
    def retract(self,t,reason):
        if self.debounce('old_retract_shadow',t,.15):self.say('Previous retraction cue · monitoring only',reason=reason);self.retract_shadow_at=t
    def start(self,key,k,p,t,clock,dur):
        if k in ('jump','jump_shared'):
            if k=='jump' or t-self.jump_input<.8:self.audio_jump_at=t
            self.say('Jump animation · context only',path=p,clock=clock);return
        if k.startswith('land_'):
            self.pending_land=None;self.fall_at=t;self.audio_jump_at=-1e9
            # If a near-simultaneous audio tap has already played, avoid a second light tap.
            if k in ('land_light','land_medium') and t-self.last.get('jump_tap',-1e9)<.35:return
            super().start(key,k,p,t,clock,dur)
            if k in ('land_heavy','land_critical'):self.fall_heartbeat=self.heartbeat
            return
        if k.startswith('interaction:'):
            if k.startswith('interaction:drink:'):
                if 'heal_combat' in p:
                    self.combat_drink_at=t;self.say('Combat heal animation · context only',path=p)
                    if self.pending_drink and t-self.pending_drink[0]<.4:
                        _,row=self.pending_drink;self.pending_drink=None;self.audio(row,t)
                    return
                self.relaxed_drink_at=t
                if self.audio_drink:self.interaction=None;self.audio_drink=False
                super().start(key,k,p,t,clock,dur)
            return
        # Preserve base context logic and observations; effect() and sample() isolate motors.
        super().start(key,k,p,t,clock,dur)
    def event(self,row,t):
        super().event(row,t)
        if str(row.get('name','')).lower()=='ply.on.damage' or self.inside(t):
            self.pending_land=None;self.audio_jump_at=-1e9
            if self.audio_drink:self.last_drink_stop=t;self.pending_drink=None;self.stop_interaction(t,'damage/vehicle')
    def audio(self,row,t):
        if row.get('result')!=0 or not row.get('name') or row.get('paused'):return
        # Never act on stale pointer-cache names, or sample index/hash guesses.
        if row.get('identity_route') not in ('event_getInfo','sound_getName'):return
        a,player,leaf=identity(row['name'])
        if not a:return
        self.say('Audio candidate '+a,name=row['name'],player_label=player,layer=row.get('layer'),call_utc_ms=row.get('call_utc_ms'),identity_route=row.get('identity_route'),inside=self.inside(t),weapon=self.weapon_mode)
        if a=='launch' and not self.inside(t) and (player or t-self.jump_input<.8):self.audio_jump_at=t;return
        if a=='landing':
            context=t-max(self.audio_jump_at,self.jump_input)<2.0
            if self.inside(t) or t-self.fall_at<.35 or t-self.last.get('jump_tap',-1e9)<.35 or (not player and not context):return
            if self.pending_land is None:self.pending_land=(t+.085,leaf)
            elif player and not self.pending_land[1].startswith(('plr_','snd_plr_')):self.pending_land=(self.pending_land[0],leaf)
            return
        if a=='retract':
            if not self.inside(t) or self.weapon_mode!='harpoon' or self.retract_used or not self.last_fire<t<self.retract_until or t-self.audio_retract_at<.35:return
            self.retract_used=True;self.retract_until=0;self.audio_retract_at=t
            self.pulse(t,'Audio retract · '+leaf,(0,0,82,82),.065,.24,90);return
        if self.inside(t):return
        combat=self.combat_drink_at>self.relaxed_drink_at and t-self.combat_drink_at<5
        combat=combat or (('health' in leaf or 'heal' in leaf) and t-self.relaxed_drink_at>2)
        if a=='drink_end':
            self.pending_drink=None
            if self.audio_drink:self.last_drink_stop=t;self.stop_interaction(t,'audio '+leaf)
            return
        if not combat and not self.audio_drink:
            if a in ('drink_start','drink_loop'):self.pending_drink=(t,row)
            return
        if t-self.last_drink_stop<.5:return
        if a=='drink_start' and (not self.audio_drink or not self.interaction or self.interaction['stage']=='decay'):
            self.interaction={'fam':'drink','stage':'loop','start':t,'loop':t,'deadline':t+1.5,'last_seen':t};self.audio_drink=True;self.drink_audio_at=t
            self.say('Audio combat drink start',name=leaf)
        elif a=='drink_loop':
            if not self.audio_drink or not self.interaction or self.interaction['stage']=='decay':self.interaction={'fam':'drink','stage':'loop','start':t,'loop':t,'deadline':t+4,'last_seen':t};self.audio_drink=True
            self.drink_audio_at=t;self.interaction.update(deadline=min(t+4,self.interaction['start']+60),last_seen=t)
    def tick(self,t):
        # Prevent animation-loop presence from extending the audio-owned watchdog.
        if self.audio_drink:
            q=self.interaction
            if q and q['stage']=='loop' and t>=q['deadline']:
                self.last_drink_stop=q['deadline'];self.stop_interaction(q['deadline'],'audio timeout');q=self.interaction
            if q and q['stage']=='decay' and t-q['end']>=.5:q=None
            self.interaction=None
            super().tick(t)
            self.interaction=q
        else:super().tick(t)
        if not self.interaction:self.audio_drink=False
        if self.pending_drink and t-self.pending_drink[0]>.4:self.pending_drink=None
        if self.pending_land and t>=self.pending_land[0]:
            _,leaf=self.pending_land;self.pending_land=None
            if t-self.fall_at>.35 and not self.inside(t):self.jump_pulse(t,'Audio jump · '+leaf,True);self.audio_jump_at=-1e9
    def sample(self,t):
        # Explicit output allowlist; no generic combat, side burner, fire, repair, fueling etc.
        a=[];keep=[]
        for start,dur,fn,p,n in self.effects:
            if t-start<dur:
                keep.append((start,dur,fn,p,n))
                if t>=start:a.append((p,fn(t-start)))
        self.effects=keep
        h=self.fall_heartbeat
        if h:
            age=t-h['start'];p=max(0,min(1,(age-3)/5))
            if age>=8:self.fall_heartbeat=None
            else:
                if t>=h['next']:h['pulse']=t;h['next']=t+.30+.95*p
                ph=t-h['pulse'];v=cl(h['amp']*(1-p)**1.65*(1 if ph<.075 else .52 if .105<=ph<.17 else 0))
                if v:a.append((8,(0,0,v,v)))
        q=self.interaction
        if q and q['fam']=='drink':
            if q['stage']=='loop' and t>=q['loop']:a.append((35,self.interaction_values('drink',t-q['loop'])))
            elif q['stage']=='decay':a.append((35,tuple(cl(v*max(0,1-(t-q['end'])/.5)) for v in q['last_levels'])))
        if not a:return ZERO,False
        p=max(x[0] for x in a);return tuple(max(v[i] for q,v in a if q==p) for i in range(4)),True
