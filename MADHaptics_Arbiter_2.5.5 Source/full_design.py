"""Test 17: full Test 14 designs + field-tested Test 16 audio paths.
No native passthrough: the single output mixer owns all four channels.
"""
from design import Engine as Base, ZERO, cl
from audio_design import identity

AUTHORED = frozenset(('shiv','shiv_other','shiv_reversal','neck','neck_end','limb','wall_start','wall_end','superman','suplex','melee','disarm','clothesline','dropkick','elbow','shield'))

def experimental(k,p):
    return k=='generic' or (k in ('suplex','grab_into') and any(x in p for x in ('fury_fireman','fury_throw')))

class Engine(Base):
    def __init__(self,log):
        super().__init__(log)
        self.audio_jump_at=-1e9;self.pending_land=None;self.fall_at=-1e9
        self.retract_shadow_at=-1e9;self.audio_retract_at=-1e9
        self.authored_clips={};self.combat_drink_path=None
        self.native_last=(-1e9,0,0);self.native_enabled=False;self.native_release=-1e9;self.was_claim=False
        self.recent_audio=[]
    def effect(self,t,name,duration,fn,priority,delay=0):
        if name.startswith('Independent finisher event'):
            if self.authored_claim(t):
                self.say('Generic finisher output withheld · authored reservation',effect=name);return
        super().effect(t,name,duration,fn,priority,delay)
    def jump_pulse(self,t,reason,confirmed=False):
        if not reason.startswith(('Non-damaging landing','Audio jump')):return False
        # Audio already passed player/context validation. Do not veto player audio
        # with the known unreliable GetVehicle/camera state. Named fall logic stays intact.
        if not reason.startswith('Audio jump'):
            return super().jump_pulse(t,reason,confirmed)
        if not self.debounce('jump_tap',t,.20 if confirmed else .38):return False
        self.jump_trial=None;self.unknown_jump=None
        self.pulse(t,reason,(0,0,8,8),.045,.09,70);return True
    def landing_cue(self,*a):pass
    def jump_end(self,*a):self.jump=None
    def fingerprint_jump(self,*a):pass
    def jump_fallback_tick(self,t):self.jump_trial=None;self.unknown_jump=None
    def retract(self,t,reason):
        if self.debounce('old_retract_shadow',t,.15):self.say('Previous retraction cue · monitoring only',reason=reason);self.retract_shadow_at=t
    def start(self,key,k,p,t,clock,dur):
        if experimental(k,p) and not (getattr(self,'animation_wrestling',False) and k in ('suplex','grab_into')):
            self.say('Retired takedown placeholder · monitoring only',kind=k,path=p,clock=clock,duration=dur);return
        if k in AUTHORED:
            # Hold from the observed entry through the clip, including pre-impact silence.
            # Actual early end can shorten this lease; all scheduled effects and state windows
            # are protected independently.
            self.authored_clips[key]=t+max(.12,min(12.,dur-clock))+.12
            self.effects=[e for e in self.effects if not e[4].startswith('Independent finisher event')]
        if k in ('jump','jump_shared'):
            if k=='jump' or t-self.jump_input<.8:self.audio_jump_at=t
            self.say('Jump animation · context only',path=p,clock=clock);return
        if k.startswith('land_'):
            self.pending_land=None;self.fall_at=t;self.audio_jump_at=-1e9
            if k in ('land_light','land_medium') and t-self.last.get('jump_tap',-1e9)<.35:return
        if k=='interaction:drink:start':
            # Only the actual animation start can set the variant; redundant entry must not
            # relabel an already active relaxed interaction.
            q=self.interaction
            if not (q and q['fam']=='drink' and q['stage'] in ('armed','loop')):
                self.combat_drink_path=p if 'heal_combat' in p else None
        if k.startswith('interaction:') and not k.startswith('interaction:drink:'):
            self.combat_drink_path=None
        super().start(key,k,p,t,clock,dur)
    def end(self,key,v,t):
        if key in self.authored_clips:self.authored_clips[key]=min(self.authored_clips[key],t+.12)
        super().end(key,v,t)
    def event(self,row,t):
        super().event(row,t)
        if str(row.get('name','')).lower()=='ply.on.damage':
            self.pending_land=None;self.audio_jump_at=-1e9
    def audio(self,row,t):
        if row.get('result')!=0 or not row.get('name') or row.get('paused'):return
        if row.get('identity_route') not in ('event_getInfo','sound_getName'):return
        a,player,leaf=identity(row['name'])
        if any(x in leaf for x in ('takehit','givehit','prehit','finisher','shiv','knife','wrestl','suplex','piledriver','parry','melee','attack_grab','attack_lunge','impact')):
            self.log('Combat audio observation',name=row['name'],layer=row.get('layer'),call_utc_ms=row.get('call_utc_ms'),handle=row.get('handle'),caller=row.get('caller'),sequence=(self.seq or self.long_move or self.clock_limb or self.melee or {}).get('key'),clips=[v['path'] for v in self.paths.values() if v['kind'] in AUTHORED and t-v['last']<.35])
        if not a:return
        self.say('Audio candidate '+a,name=row['name'],player_label=player,layer=row.get('layer'),call_utc_ms=row.get('call_utc_ms'),identity_route=row.get('identity_route'),inside=self.inside(t),weapon=self.weapon_mode)
        if a=='launch':
            if player or t-self.jump_input<.8:self.audio_jump_at=t
            return
        if a=='landing':
            context=t-max(self.audio_jump_at,self.jump_input)<2.0
            if t-self.fall_at<.35 or t-self.last.get('jump_tap',-1e9)<.35 or (not player and not context):return
            if self.pending_land is None:self.pending_land=(t+.085,leaf,player)
            elif player and not self.pending_land[2]:self.pending_land=(self.pending_land[0],leaf,True)
            return
        if a=='retract':
            # Exact Test 16 admission and motor pattern, unchanged.
            if not self.inside(t) or self.weapon_mode!='harpoon' or self.retract_used or not self.last_fire<t<self.retract_until or t-self.audio_retract_at<.35:return
            self.retract_used=True;self.retract_until=0;self.audio_retract_at=t
            self.pulse(t,'Audio retract · '+leaf,(0,0,82,82),.065,.24,90);return
        # No audio start or loop of any kind can open or extend a drinking session.
        q=self.interaction
        if a=='drink_end' and self.combat_drink_path and q and q['fam']=='drink' and q['stage']=='loop' and t>=q['loop']:
            # Specific stop evidence only; retain the existing animation and hard timeout
            # routes for sessions without this event. Do not apply to relaxed or water fill.
            self.stop_interaction(t,'combat drinking audio stop · '+leaf)
    def tick(self,t):
        super().tick(t)
        if not self.interaction or self.interaction['fam']!='drink':self.combat_drink_path=None
        if self.pending_land and t>=self.pending_land[0]:
            _,leaf,player=self.pending_land;self.pending_land=None
            if t-self.fall_at>.35:
                self.jump_pulse(t,'Audio jump · '+leaf,True);self.audio_jump_at=-1e9
        self.authored_clips={k:v for k,v in self.authored_clips.items() if t<v}
    @staticmethod
    def side_values(age):
        # Match the user's approved standalone SideBurner_Preview.ps1 exactly.
        if age<.15:return (0,0,0,5 if age<.045 or .075<=age<.12 else 0)
        if age<.45:return (0,0,0,cl(5+5*(age-.15)/.30))
        b=age-.45
        left=0 if b<3 else 10*(b-3) if b<4 else 10+10*(b-4)/.5 if b<4.5 else 20
        return (0,0,cl(left),10)
    def authored_claim(self,t):
        return bool(any(t<v for v in self.authored_clips.values()) or self.seq or self.long_move or self.clock_limb or self.melee or self.disarm or self.shield or (self.finisher_claim and t<=self.finisher_claim[0]))
    def reservation(self,t):
        reasons=[]
        if self.authored_claim(t):reasons.append('authored sequence')
        if any(t<s+d and not name.startswith('Shotgun shot') for s,d,_,_,name in self.effects):reasons.append('scheduled or active custom effect')
        for name in ('fire','bail','heartbeat','interaction'):
            if getattr(self,name) is not None:reasons.append(name)
        if self.side_hold:reasons.append('side burner')
        if self.repair_start is not None:reasons.append('repair')
        if self.equip_pending:reasons.append('scheduled equip')
        if self.pending_land:reasons.append('pending audio landing')
        if t<self.native_until:reasons.append('elbow custom amplification window')
        return reasons
    def sample(self,t):
        if self.authored_claim(t):
            self.effects=[e for e in self.effects if not e[4].startswith('Independent finisher event')]
        values,claim=super().sample(t)
        return values,bool(claim or self.reservation(t))
    def native(self,l,r,t):
        self.native_last=(t,l,r)
        super().native(l,r,t)
    def mix(self,t,custom,claim):
        # Native requests NEVER go directly to the device. Only this output writer.
        # Avoid replaying a request captured inside a completed custom reservation.
        if claim:
            self.was_claim=True;self.native_release=t
            return tuple(custom),'custom'
        if self.was_claim:self.native_release=t;self.was_claim=False
        stamp,l,r=self.native_last
        if not self.native_enabled:return ZERO,'native disabled'
        if stamp<=self.native_release or t-stamp>.25:return ZERO,'native waiting'
        return (0,0,cl(l*100/65535),cl(r*100/65535)),'native'
