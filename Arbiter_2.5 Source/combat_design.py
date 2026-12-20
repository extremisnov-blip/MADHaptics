"""Test 19b: combat-scoped accents, paired asset fallback, single motor owner.
All event names refer exclusively to the game's audio/animation resources.
"""
import json,math,re
from pathlib import Path
from full_design import Engine as Previous, AUTHORED, identity
from design import ZERO, cl, kind, LIMB_CUES, routine_path
PAIR=json.loads((Path(__file__).parent/'MaxObserver'/'paired_clips.json').read_text())
PRIMARY={q['primary'] for q in PAIR.values()}

# Explicit preservation of the named standard and disarm designs.  Reversal v2
# and the standing-behind variant had no individual intermediate timing in Test 18.
HAND_SHIV=frozenset(('sk012_mmax_fby_ca_combat_shiv_standing_front_kill.ban',
    'sk012_mmax_fby_ca_combat_shiv_kneeling_front_kill.ban',
    'sk012_mmax_fby_ca_combat_shiv_kneeling_behind_kill.ban',
    'sk012_mmax_fby_cu_combat_counter_disarm_shiv_l.ban',
    'sk012_mmax_fby_cu_combat_counter_disarm_shiv_r.ban',
    'sk012_mmax_fby_cu_combat_counter_disarm_reversal_shiv_l.ban',
    'sk012_mmax_fby_cu_combat_counter_disarm_reversal_shiv_r.ban'))

def family(k,p):
    n=p.rsplit('/',1)[-1]
    if k in ('shiv','shiv_other','shiv_reversal') and n not in HAND_SHIV and not any(x in n for x in ('silent_kill','stealth')):return 'shiv'
    if k in ('neck','limb') and n not in LIMB_CUES and any(x in n for x in ('armbreak','armbar','throw_knee_arm','ankle_break','stompkick_l_counter')):return 'counter'
    if k=='suplex' and any(x in n for x in ('fury_fireman','fury_throw')):return 'wrestling'
    return None

def audio_category(n):
    n=str(n).lower().replace('\\','/').rsplit('/',1)[-1].removesuffix('.wav')
    if 'silent_kill' in n or n.startswith('excl_'):return None
    if re.search(r'(?:^|_)(?:knife|shiv)_(?:draw|pullout)(?:_|$)',n):return 'equipment'
    if ('knife' in n or 'shiv' in n) and ('woosh' in n or 'whoosh' in n):return 'motion'
    if re.search(r'(?:knife|shiv)_hit_slice',n):return 'sweep'
    if re.search(r'(?:knife|shiv)_(?:hit_stab|givehit_stab)',n):return 'contact'
    if any(x in n for x in ('bonecrack','bonebreak','armbreak','legbreak','leg_break','ankle_break','bone_crack')):return 'counter_accent'
    if 'impact_fury_throw' in n or re.fullmatch(r'npc_takehit_fury_finisher_\d+',n):return 'wrestling_accent'
    if 'bodyfall' in n:return 'bodyfall'
    return None

class Engine(Previous):
    def __init__(self,log):
        super().__init__(log)
        self.procedural=None;self.pair_fallback={};self.primary_seen={};self.pair_pending={};self.last_audio_edge={};self.drink_tap_at=-1e9;self.drink_start_at=-1e9;self.drink_block_until=-1e9;self.jump_launch_at=-1e9;self.jump_request_at=-1e9;self.lt_edge_at=-1e9;self.lt_used_at=-1e9;self.barge_at=-1e9
        self.combat_open=False;self.combat_hint_at=-1e9;self.combat_end_at=-1e9;self.stealth_until=-1e9
    def _combat_context(self,t):
        # Combat ID 27/28 are the observed begin/end notifications.  A bounded
        # player-animation / combat-event lease recovers a missed begin.
        recent=self.combat_hint_at
        return recent>self.combat_end_at and 0<=t-recent<=(12.0 if self.combat_open else 3.0)
    def _cue_edge(self,category,t):
        # A single host-time debounce across scoped and unscoped routes, so
        # event/sample duplicates or a newly acquired scope cannot replay a cue.
        key=('combat_accent',category)
        if t-self.last_audio_edge.get(key,-1e9)<.10:return False
        self.last_audio_edge[key]=t
        return True
    def _uniform_accent(self,t,name):
        levels=self.td((38,38,100,100))
        self.effect(t,name,.105,lambda age:tuple(cl(v*(1 if age<.028 else .5 if age<.045 else 1 if age<.075 else max(0,1-(age-.075)/.03))) for v in levels),100)
    def _free_audio(self,row,n,cat,t):
        if not self._combat_context(t) or t<self.stealth_until or self.authored_claim(t):return
        # Only existing short effects, no synthetic takedown session or timer.
        if cat=='contact':
            if row.get('identity_route')!='event_getInfo':return
        elif cat not in ('counter_accent','wrestling_accent'):return
        if not self._cue_edge(cat,t):return
        if cat=='contact':self._uniform_accent(t,'Procedural · free contact accent')
        elif cat=='counter_accent':self.pulse(t,'Procedural · free counter accent',(45,45,100,100),.085,.43,100)
        else:self.pulse(t,'Procedural · free movement accent',(0,0,38,38),.055,.12,92)
        self.say('Combat audio accepted · no animation required',category=cat,name=n,combat_open=self.combat_open)
    def _clear_free_audio(self):
        self.effects=[e for e in self.effects if not e[4].startswith('Procedural · free ')]
    def _drop_proc(self,reason,t):
        if self.procedural:self.say('Procedural session ended',reason=reason,family=self.procedural['family'],closed=self.procedural['closed'])
        self.procedural=None
    def _cancel_proc_effects(self):self.effects=[e for e in self.effects if not e[4].startswith('Procedural ·')]
    def anim(self,row,t):
        names=[str(p).lower().replace('\\','/') for p in row.get('clip_paths',[])]
        clock=row.get('clock_s');dur=row.get('duration_s');w=row.get('weight',1)
        if not all(isinstance(x,(int,float)) and math.isfinite(x) for x in (clock,dur,w)) or w<.025:return super().anim(row,t)
        if not getattr(self,'disable_drink_movement_veto',False) and self.interaction and self.interaction['fam']=='drink' and self.combat_drink_path and any('/mmax/' in p and (routine_path(p) or any(x in p for x in ('evade','attack_','counter_','sprint_barge'))) and 'heal_' not in p for p in names) and t-self.interaction['start']>.35 and w>=.45:
            self.stop_interaction(t,'observed player movement interruption');self.drink_block_until=t+.45
        if any('/mmax/' in p and 'sprint_barge' in p for p in names):self.barge_at=t
        if w>=.10:
            for p in names:
                if '/mmax/' not in p:continue
                leaf=p.rsplit('/',1)[-1]
                if any(x in leaf for x in ('silent_kill','stealth')) and any(x in leaf for x in ('shiv','knife','kill','takedown')):
                    self.stealth_until=max(self.stealth_until,t+max(.2,min(12,dur-clock))+.12)
                    self._clear_free_audio()
                if ('_cu_' in leaf or '_ca_' in leaf) and any(x in leaf for x in ('attack','combat','parry','counter','fury','finisher','execution','necksnap','armbreak')):
                    self.combat_hint_at=t
        # Process player paths normally, alias to an already-started NPC fallback control if necessary.
        player=[p for p in names if '/mmax/' in p or '/chumbucket/' in p or 'genr_fby_gr_jump_short_fwd' in p]
        if player:
            alias=[p for p in player if p in self.pair_fallback and t-self.pair_fallback[p]['seen']<.5]
            for p in player:
                if p in PRIMARY:self.primary_seen[p]=t;self.pair_pending.pop(p,None)
            if alias:
                for p in alias:
                    a=self.pair_fallback[p];a['seen']=t;a['primary']=True
                    # Keep one logical clock; avoid rewind across actor handoff.
                    key=a['control']+'|'+p;v=self.paths.get(key)
                    if not v or clock+.14>=v['clock']:super().anim(dict(row,clip_paths=[p],control=a['control']),t)
                player=[p for p in player if p not in alias]
            if player:super().anim(dict(row,clip_paths=player),t)
            # The live procedural state follows the actual animation clock.
            q=self.procedural
            if q and q['path'] in names:q.update(clock=clock,dur=dur,last=t)
        elif not names:super().anim(row,t)
        for p in names:
            pair=PAIR.get(p)
            if not pair:continue
            primary=pair['primary'];a=self.pair_fallback.get(primary)
            if self.debounce('paired_observed:'+p,t,.65):self.say('Paired NPC animation observed',reaction=p,primary=primary,clock=clock,duration=dur,late=pair['late'],max_recent=t-self.primary_seen.get(primary,-1e9)<.32)
            if pair['late']:
                if kind(primary)=='suplex' and any(x in primary for x in ('fury_suplex','fury_piledriver')) and clock<.25 and w>=.10 and not self.authored_claim(t) and not self.procedural and t-self.primary_seen.get(primary,-1e9)>3 and t-self.last.get('long_impact',-1e9)>2 and self.debounce('late_pair_close:'+primary,t,2):
                    self.last['long_impact']=t
                    self.pulse(t,'Paired late recovery · existing long-move accent',self.td((50,50,100,100)),.13,.73,100)
                    self.say('Late paired recovery · closing only',primary=primary,reaction=p)
                continue
            if t-self.primary_seen.get(primary,-1e9)<.40:continue
            if a and t-a['seen']<.50:
                a['seen']=t
                if not a['primary']:
                    super().anim(dict(row,clip_paths=[primary],control=a['control']),t)
                    if self.procedural and self.procedural['path']==primary:self.procedural.update(clock=clock,dur=dur,last=t)
            elif clock<=.30 and dur>.35:
                # Short grace to let Max's own clip take priority; all late aliases only logged.
                old=self.pair_pending.get(primary)
                self.pair_pending[primary]=(old[0] if old else t+.06,p,dict(row,clip_paths=[primary]),t)
    def start(self,key,k,p,t,clock,dur):
        restored=getattr(self,'animation_wrestling',False) and k in ('suplex','grab_into')
        fam=None if restored else family(k,p)
        if fam or k in AUTHORED:self.combat_hint_at=t
        if k in ('shiv','shiv_other','shiv_reversal') and any(x in p for x in ('silent_kill','stealth')):return
        if k=='fire' and self.weapon_mode=='thunderstick' and self.weapon_explicit:
            if self.debounce('thunderstick_sweep',t,.65):
                self.effect(t,'Thunderstick · delayed trigger sweep',.16,lambda age:(cl(35*(1-age/.08)),0,0,0) if age<.08 else (0,cl(35*(1-(age-.08)/.08)),0,0),90,delay=.40)
            return
        if k in ('jump','jump_shared'):self.jump_launch_at=t
        if k.startswith('land_'):self.jump_launch_at=-1e9
        if k=='generic' or (not restored and k=='grab_into' and ('fury_fireman' in p or 'fury_throw' in p)):
            self.say('Retired generic takedown candidate',path=p,kind=k);return
        if fam:
            if self.authored_claim(t):self.say('Procedural admission withheld by handmade owner',path=p);return
            q=self.procedural
            if q and q['path']==p and t-q['last']<.5:return
            if q:self._drop_proc('new scoped clip',t);self._cancel_proc_effects()
            self.procedural={'family':fam,'path':p,'key':key,'start':t-clock,'clock':clock,'dur':dur,'last':t,'until':t+max(.15,min(12,dur-clock))+.35,'closed':False,'last_accent':-1e9,'fallback':None,'rise':fam=='counter' and any(x in p for x in ('armbreak','armbar','throw_knee_arm'))}
            self.reset_weapon_chain();self.effects=[e for e in self.effects if not e[4].startswith('Independent finisher event')]
            self.say('Procedural session armed',family=fam,path=p,clock=clock,duration=dur);return
        if k in AUTHORED and k not in ('neck_end','wall_end'):
            self._drop_proc('handmade owner',t);self._cancel_proc_effects()
        super().start(key,k,p,t,clock,dur)
    def end(self,key,v,t):
        q=self.procedural
        if q and q['key']==key:q['until']=min(q['until'],t+.25);q['ended']=t
        super().end(key,v,t)
    def effect(self,t,name,duration,fn,priority,delay=0):
        if name.startswith('Independent finisher event') and self.procedural:return
        super().effect(t,name,duration,fn,priority,delay)
    def _final(self,t,reason):
        q=self.procedural
        if not q or q['closed']:return
        q['closed']=True;q['fallback']=None;q['last_accent']=t;q['rise']=False
        self._cancel_proc_effects()
        if q['family']=='shiv':
            # Preserve Test 14/17's shiv-other closing waveform.
            levels=self.td((38,38,100,100))
            self.effect(t,'Procedural · closing accent '+reason,.105,lambda age:tuple(cl(v*(1 if age<.028 else .5 if age<.045 else 1 if age<.075 else max(0,1-(age-.075)/.03))) for v in levels),100)
        else:self.pulse(t,'Procedural · closing accent '+reason,(45,45,100,100),.085,.43,100)
    def audio(self,row,t):
        if row.get('result')!=0 or not row.get('name') or row.get('paused') or row.get('identity_route') not in ('event_getInfo','sound_getName'):return
        n=str(row['name']).lower().replace('\\','/').rsplit('/',1)[-1];a,player,_=identity(row['name'])
        if 'watertap' in n or 'water_tap' in n:self.drink_tap_at=t;self.drink_block_until=t+.8
        if a=='launch' and (player or t-self.jump_request_at<.45):self.jump_launch_at=t
        # Shared landing needs a real launch, not a held unrelated button. Player-labelled audio stays unchanged.
        if a=='landing' and not player and t-self.jump_launch_at>2:
            # A fresh LT edge, not the continuously refreshed A/LT held state.
            # A real landing sound is still mandatory. Reject recently observed seat clips.
            if self.lt_edge_at>self.lt_used_at and 0<=t-self.lt_edge_at<=1.35 and t-self.barge_at>.4 and not (t-self.seat_at<.55 and self.seat_at>self.onfoot_at):
                self.jump_launch_at=t;self.audio_jump_at=t
                self.say('Shared landing recovered · recent LT edge',name=n,edge_age=t-self.lt_edge_at)
            else:
                self.say('Shared landing rejected · no recent launch',name=n);return
        if a=='drink_start' and player and ('heal' in n or 'health' in n):self.drink_start_at=t
        # Recover only a specific health-loop sequence with prior health-start; water fill cannot start drinking.
        if a=='drink_loop' and player and 'health' in n and t-self.drink_start_at<2 and t>self.drink_block_until and t-self.drink_tap_at>1.5 and not self.interaction:
            self.interaction={'fam':'drink','stage':'loop','start':t,'loop':t,'deadline':t+2.0,'last_seen':t,'audio_recovered':True};self.combat_drink_path='audio health recovery';self.say('Combat drink recovered from named audio')
        if a=='drink_loop' and self.interaction and self.interaction.get('audio_recovered') and t>self.drink_block_until:self.interaction['last_seen']=t;self.interaction['deadline']=min(t+2,self.interaction['start']+15)
        super().audio(row,t)
        if a=='landing' and self.pending_land:self.lt_used_at=max(self.lt_used_at,self.lt_edge_at)
        cat=audio_category(n);q=self.procedural
        # Match Test 19's high-level uniform contact classification, including
        # reused event names; sample aliases cannot independently trigger it.
        contact=('knife' in n or 'shiv' in n) and any(x in n for x in ('hit','stab','slice','givehit')) and not n.startswith('excl_')
        if contact:cat='contact'
        if not cat or self.authored_claim(t) or t<self.stealth_until:return
        active=bool(q and t<=q['until'] and (not q['closed'] or q['family']=='shiv' and 0<=t-q.get('completion_at',-1e9)<=.12))
        allowed={'shiv':{'contact'},'counter':{'counter_accent'},'wrestling':{'wrestling_accent','bodyfall'}}
        if not active or cat not in allowed[q['family']]:
            self._free_audio(row,n,cat,t);return
        if cat=='contact':
            if row.get('identity_route')!='event_getInfo' or not self._cue_edge(cat,t):return
            q['last_contact']=t;q['last_accent']=t;q['hum_resume']=t+.15
            self._uniform_accent(t,'Procedural · uniform contact accent')
            self.say('Procedural audio accepted',family='shiv',category='contact',name=n,clock=q['clock']);return
        if not self._cue_edge(cat,t):return
        q['last_accent']=t
        self.say('Procedural audio accepted',family=q['family'],category=cat,name=n,clock=q['clock'])
        if cat=='counter_accent':
            q['rise']=False
            self.pulse(t,'Procedural · counter accent',(45,45,100,100),.085,.43,100)
            if q['clock']>=max(.30,q['dur']-.65):q['closed']=True;q['fallback']=None
        elif cat in ('wrestling_accent','bodyfall'):
            if q['clock']>=max(.35,q['dur']-.70):self._final(t,'audio')
            elif cat=='wrestling_accent':self.pulse(t,'Procedural · movement accent',(0,0,38,38),.055,.12,92)
    def button(self,down,t,jump=False,lt=0):
        if lt>=30 and not self.lt_down:self.lt_edge_at=t
        super().button(down,t,jump,lt)
    def event(self,row,t):
        n=str(row.get('name','')).lower();q=self.procedural
        if row.get('type')=='combat_move':
            cid=str(row.get('id'))
            if cid=='27':self.combat_open=True;self.combat_hint_at=t
            elif cid=='28':
                self.combat_open=False;self.combat_end_at=t
                self._drop_proc('combat ended',t);self._cancel_proc_effects();q=None
                self.pair_pending.clear()
            elif cid not in ('29','30','34'):self.combat_hint_at=t
        if n=='act_press_jump' and (row.get('details') or {}).get('player_match'):self.jump_request_at=t
        if n=='ply.on.damage':self.drink_block_until=t+.45
        if q and not q['closed']:
            if q['family'] in ('counter','wrestling') and re.fullmatch(r'fury_gain_[1-5]',n) and q['clock']>=max(.25,q['dur']-.9):q['fallback']=t+.16
            if q['family']=='shiv' and row.get('type')=='combat_move' and str(row.get('id'))=='31':
                # Only a recently observed audio contact can be confirmed by completion.
                q['closed']=True;q['completion_at']=t;q['fallback']=None;q['rise']=False
                self.say('Procedural shiv completion observed',audio_closed=True)
        super().event(row,t)
    def tick(self,t):
        for p,(due,npc,row,seen) in list(self.pair_pending.items()):
            if t<due:continue
            self.pair_pending.pop(p,None)
            if t-seen>.3 or t-self.primary_seen.get(p,-1e9)<.4 or self.authored_claim(t) or self.procedural:continue
            ctrl='paired:'+str(row.get('control'))+':'+p.rsplit('/',1)[-1]
            self.pair_fallback[p]={'control':ctrl,'seen':t,'primary':False}
            self.say('Paired NPC fallback activated',reaction=npc,primary=p,clock=row.get('clock_s'))
            super().anim(dict(row,control=ctrl),t)
        self.pair_fallback={p:q for p,q in self.pair_fallback.items() if t-q['seen']<.55}
        pending=self.pending_land
        super().tick(t)
        if pending and not self.pending_land:self.jump_launch_at=-1e9
        q=self.procedural
        if q:
            if q['family']=='shiv' and q['clock']>=q['dur']-.045:q['closed']=True
            if q['fallback'] is not None and not q['closed'] and q['fallback']<=t<=q['until'] and t-q['last_accent']>.20:self._final(t,'late Fury fallback')
            if t>q['until'] or t-q['last']>.65:self._drop_proc('clip ended or watchdog',t)
    def reservation(self,t):
        return super().reservation(t)+(['procedural scoped sequence'] if self.procedural else [])
    def sample(self,t):
        # Never let a previously queued free accent fill a handmade silence.
        if self.authored_claim(t) or not self._combat_context(t) or t<self.stealth_until:self._clear_free_audio()
        q=self.procedural
        if q and q['family']=='shiv' and not q['closed'] and not self.authored_claim(t):
            resume=max(q['start']+.10,q.get('hum_resume',-1e9))
            v=cl(5*min(1,max(0,(t-resume)/.12)))
            e=(t,.001,lambda age:(v,v,0,0),92,'Procedural · hum sample');self.effects.append(e)
            out=super().sample(t);self.effects=[x for x in self.effects if x[4]!=e[4]];return out
        if q and not q['closed'] and q['rise'] and not self.authored_claim(t):
            # Same buildup style as existing authored limb family; no precomputed contact time.
            v=cl(16*min(1,max(0,(t-q['start'])/.65)))
            # A temporary effect participates in the existing priority mixer and is removed after sampling.
            e=(t,.001,lambda age:self.td((v,v,0,0)),92,'Procedural · rise sample');self.effects.append(e)
            out=super().sample(t);self.effects=[x for x in self.effects if x[4]!=e[4]];return out
        return super().sample(t)
