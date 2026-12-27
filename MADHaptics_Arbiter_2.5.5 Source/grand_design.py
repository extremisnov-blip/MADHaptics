"""Grand Test: animation-scoped controller effects, inherited non-combat runtime.
Motor order LT, RT, L, R. Static markers are timing candidates, not live events.
"""
import csv,math,re,sys
import strikes
from pathlib import Path
from design import Engine as Original, ZERO, cl, kind, LIMB_CUES
from full_design import Engine as Full
from test20_design import Engine as Previous, CREATURES, leaf
from audio_design import identity
from combat_design import PAIR
from combat_cues import (build_cue_index, LIMB_ACTION, BAT_ACTION,
                         opposing_finish, execution_finish)
sys.path.insert(0,str(Path(__file__).parent/"ArbiterRuntime"))
from MadMax_HapticArbiter_Capture import GameplayMixer, Vehicle, PROFILES

CAT={r['path'].lower():r for r in csv.DictReader((Path(__file__).parent/'MaxObserver/clips.csv').open(encoding='utf-8-sig'))}
CONTACTS=build_cue_index(CAT)
LONG={'fury_suplex':1.,'fury_piledriver':1.13333,'fury_fireman':.93333,'fury_throw':1.}
GAINS={'fury_gain_'+str(i) for i in range(1,5)} # 5 is outcome-only Fury Kill
CHAIN={'chain','chain_rise'}
WALL={'wall','wallslam','wall_combo'}
# Provisional catalogue mapping: enhanced variants, not verified upgrade metadata.
def master_shiv(p):
    n=leaf(p)
    return ('reversal_shiv' in n and '_v2.' in n) or ('shiv_execution' in n and '_v1.' in n)


def family(p):
    n=leaf(p)
    if '/mmax/' not in p:return None
    if any(x in n for x in ('_idle','_ready','_abort','pickup','equip','holster','_aim')):return None
    if 'react_grab_back_counter_knife_stabeye' in n:return 'shiv'
    if 'parry_disarm_bat' in n or ('combat_counter_disarm_shiv' in n and 'reversal' not in n):return 'disarm'
    if 'shiv' in n or 'brutality_knife' in n:return 'shiv'
    if '_into' in n:return None
    # Shared disarm markers are already assigned above. Resolve the other Max
    # actions before excluding ordinary reactions, counters and two-hand clips.
    action=CONTACTS.get(p,(None,None))[0]
    if action==LIMB_ACTION:
        return 'arm' if any(x in n for x in ('armbreak','armbar','throw_knee_arm')) else 'limb'
    if '_react_' in n or 'parry' in n or 'counter' in n:return None
    if 'brutality_critical_necksnap_' in n:return 'execution'
    if 'close_kick_vs_critical_kneeling' in n:return 'ground_kick'
    for x in LONG:
        if n.endswith(x+'.ban'):return x
    if 'fury_dropkick' in n:return 'dropkick'
    if 'fury_clothesline' in n:return 'clothesline'
    if '2h_' in n:return None # keep original weapon execution / disarm
    if 'critical_floor_necksnap' in n:return 'ground_execution'
    if 'necksnap' in n:return 'execution'
    if re.search(r'(?:arm|leg|ankle|limb)[_-]?(?:break|breaking)|(?:break|breaking)[_-]?(?:arm|leg|ankle|limb)',n):return 'limb'
    if 'heavy_start' in n and ('wallcombo' in n or 'midhigh_combo' in n):
        cues=CAT.get(p,{}).get('authored_cue_names','')
        if 'MaxWallslam' in cues:return 'wallslam'
        return None
    if 'heavy_end' in n and any(x in n for x in ('wallcombo','badwallcombo','lowwallcombo','midlowwallcombo','midhigh_combo')):return 'wall_end'
    if any(x in n for x in ('wallcombo','badwallcombo','lowwallcombo','midlowwallcombo','midhigh_combo')) and n.endswith('_start.ban'):return None
    if re.search(r'attack_close_[1-5]_heavy_',n):return 'chain_rise' if 'kneeoverhand' in n else 'chain'
    if 'sprint_barge' in n:return 'barge'
    if 'fury_chain3_stompkick' in n or 'attack_critical_floored_kick' in n or re.search(r'special_critical_(?:footballkick|pushkick)',n):return 'ground_kick'
    if 'special_critical_floored_stomp' in n:return 'stomp'
    if 'execution' in n and not any(x in n for x in ('weapon','shotgun')):return 'execution'
    if 'superman' in n and 'attack_heavy' in n:return 'superman'
    if 'evade' in n or ('roll_to_run' in n and 'fall_' not in n):return 'evade'
    return None

def armed_rear(p):
    return 'sk012_mmax_fby_ca_2h_brutality_critical_necksnap_back_' in p

def marker(p,f,d):
    if f in LONG:return LONG[f]
    if p in CONTACTS and CONTACTS[p][1] is not None:return CONTACTS[p][1]
    if f=='disarm':return min(d*.85,2.16667)
    if f=='superman':return .6
    if f=='stomp':return .46667
    if f=='ground_kick':return .3 if 'critical_floored_kick' in p else .4
    if f=='clothesline':return .51667
    if leaf(p) in LIMB_CUES:return LIMB_CUES[leaf(p)][-1]
    r=CAT.get(p,{})
    times=r.get('authored_cue_times','')
    matches=[float(x) for x in re.findall(r'(\d+(?:\.\d+)?)s:\s*(?:\|\s*)?(?:MaxPerfectCounterLimbBreak|MaxChainFinisher\d|MaxWallslam|ACT_PREHIT_FURY_FINISHER|ACT_HIT\s*\|\s*MaxChainFinisher\d)',times)]
    if matches:return min(matches)
    return max(.12,d*.65)

class Engine(Previous):
    def __init__(self,log):
        super().__init__(log);self.grand=None;self.grand_recent={};self.grand_instances={};self.evade_mode='all';self.evade_last=-1e9;self.native_run=True;self.native_eligible=False;self.last_mix_claim=False;self.throw_aim_at=-1e9;self.throw_at=-1e9;self.throw_exploded=False;self.last_damage=-1e9;self.pending_audio=[];self.weapon_inactivity_only=True;self.basic=GameplayMixer();self.drive=Vehicle(speed_feedback=True);self.drive_at=-1e9;self.drive_identity=None;self.drive_claim=False;self.basic.telegraph_intensity='off';self.drink_stop_at=-1e9;self.drink_ended_held=False;self.drink_request_at=None;self.wall_seen=-1e9;self.wall_end_seen={};self.wall_closed_at={};self.shot_end_seen={};self.drink_cue=None
        self.repair_exit_at=-1e9;self.repair_seat_at=-1e9;self.repair_onfoot_at=-1e9;self.repair_drive=False;self.experiment={};self.exp_seen={};self.last_vehicle_shot=-1e9;self.last_sniper=-1e9;self.last_perfect=-1e9;self.last_counter_ready=-1e9;self.weapon_attack_at=-1e9;self.heavy_ground=None;self.ground_issued_at=-1e9;self.camera_observed=None;self.sniper_context_at=-1e9;self.sniper_context_off=-1e9
    def effect(self,t,name,duration,fn,priority,delay=0):
        if name.startswith(('Independent finisher event','Procedural ·','Dynamic wrestling','Paired late recovery','Elbow native impact')):return
        if name in ('Shield shatter hit 1','Shield shatter hit 2'):delay+=.10
        elif name.startswith('Evade movement'):delay+=.30
        elif name=='Thunderstick · delayed trigger sweep':
            name='Thunderstick · paired impulse hill';duration=.20;fn=self._throw_hill
        if name.startswith('Thunderstick explosion'):return
        super().effect(t,name,duration,fn,priority,delay)
    @staticmethod
    def _throw_hill(a):
        v=cl(50*max(0,1-abs(2*a/.20-1)))
        return (v,v,0,10 if .075<=a<.135 else 0)
    def pulse(self,t,name,levels,hold=.06,decay=.25,priority=80,delay=0):
        if name.startswith(('Shotgun shot','Vehicle shotgun shot')):
            decay*=.85
            # Preserve initial strength; reduce the tail amplitude as well as duration.
            return self.effect(t,name,hold+decay,lambda a:tuple(cl(v*(1 if a<hold else .90*max(0,1-(a-hold)/decay)**1.15)) for v in levels),priority,delay)
        return super().pulse(t,name,levels,hold,decay,priority,delay)
    def _free_audio(self,*a):pass
    def drink_input(self,down,t):
        old=self.drink_down;self.drink_down=down
        if down is not True:
            self.drink_request_at=None;self.drink_ended_held=False;self.drink_cue=None
            if self.interaction and self.interaction['fam']=='drink':self.stop_interaction(t,'drink button released')
        elif old is not True:
            self.drink_ended_held=False;self.drink_request_at=t;self.drink_cue=None
            self.say('Drink button armed, waiting for loop evidence')
    def _drink_stop(self,t,reason):
        self.stop_interaction(t,reason)
    def _water_value(self,t,v):
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0:return
        self.water=v;self.water_at=t
        if v==0:self.stop_interaction(t,'validated empty canteen')
    def _drink_start(self,t,combat,clock=0,source='animation',loop=False):
        if self.drink_down is not True or self.drink_ended_held or self.drink_request_at is None:return
        if self.water==0 and t-self.water_at<.6:return
        if self.grand and not self.grand['closed'] or self.melee:return
        q=self.interaction
        if q and q['fam']!='drink':return
        if self.drink_cue is None:
            self.say('Drinking corroboration',source=source)
            self.drink_cue=source
        if not loop:return
        if self.water==0:self.water=None
        if not q:
            self.interaction=q=dict(fam='drink',stage='loop',start=t,loop=t,combat=combat,held_confirmed=True)
            self.say('Drinking loop confirmed',source=source,wait_ms=round((t-self.drink_request_at)*1000))
        q.update(last_seen=t,deadline=t+1.35)
    def interaction_phase(self,fam,phase,t,dur,combat=False,clock=0):
        if fam!='drink':
            if phase=='start' and self.interaction and self.interaction['fam']=='drink':self.stop_interaction(t,'new interaction')
            return Original.interaction_phase(self,fam,phase,t,dur,combat,clock)
        if phase=='end':self.stop_interaction(t,'animation end');return
        if phase in ('start','loop'):self._drink_start(t,combat,clock,source='animation '+phase,loop=phase=='loop')
    def stop_interaction(self,t,reason):
        if self.interaction and self.interaction['fam']=='drink':
            self.interaction=None;self.drink_stop_at=t;self.combat_drink_path=None;self.drink_ended_held=self.drink_down is True;self.say('Drinking stopped',reason=reason)
        elif reason in ('animation end','confirmed drink stop audio','validated empty canteen'):
            if self.drink_down is True:self.drink_ended_held=True
        elif reason not in ('validated empty canteen','drink button released'):super().stop_interaction(t,reason)
    def _throw(self,t,reason,clock=0):
        if not self.debounce('onfoot_thunderstick',t,.9):return
        self.throw_aim_at=-1e9
        self.throw_at=t;self.throw_exploded=False
        self.effect(t,'On-foot Thunderstick · paired impulse hill',.20,self._throw_hill,90,delay=max(0,.40-clock))
    def _cancel(self,t,reason):
        if self.grand:self.say('Grand sequence ended',family=self.grand['family'],reason=reason,clock=self.grand['clock'],hits=self.grand['hits'])
        self.grand=None
        self._clear_buildup()
    def _clear_buildup(self):
        # A new clip or watchdog can stop a buildup. Completed hits own their
        # finite envelopes independently, even when the next clip blends in.
        pending={'Grand · opening jolt','Grand · limb audio texture'}  # Confirmed contacts survive clip handoffs.
        self.effects=[e for e in self.effects if e[4] not in pending]
    @staticmethod
    def _fresh(q,t):
        # In 05d a confirmed dropkick's bodyfall arrived 482 ms after the
        # last sample. Only a confirmed contact may wait for this landing.
        grace=.55 if q['family']=='dropkick' and q['contact'] else .48
        return t-q['last']<grace and t<=q['until']
    def _arm(self,p,f,row,t):
        c,d,w=row['clock_s'],row['duration_s'],row['weight'];ctrl=str(row.get('control','?'))
        if f=='barge':self.barge_at=t;return
        if f=='evade':
            # Dedicated player audio owns onset; animation is context only.
            if self.interaction and self.interaction['fam']=='drink' and c<.25:self.stop_interaction(t,'evade')
            return
        if f in ('stomp','ground_kick') and self.stomp_sound and t-self.stomp_sound[0]<.4:return
        if f in ('chain','chain_rise') and self.fury:return
        q=self.grand
        if f=='wall_end':
            # Only a matching Wall Slam can use end-clip recovery.
            prev=self.wall_end_seen.get(p)
            self.wall_end_seen[p]=(t,c)
            if prev and t-prev[0]<.9 and c>=prev[1]-.15:return
            if c>.45:return
            stem=p.replace('_heavy_end.ban','_heavy_start.ban')
            if t-self.wall_closed_at.get(stem,-1e9)<1.8:return
            end_family=family(stem)
            if q and not q['closed'] and q['path']==stem and q['family']==end_family:
                if end_family=='wallslam':
                    self._close(t,'matching Wall Slam recovery')
            elif not q and end_family=='wallslam':
                self.wall_closed_at[stem]=t
                self.pulse(t,'Grand · wall slam',(38,38,100,100),.085,.47,100)
                self.say('Grand wall end recovery',family=end_family,path=p,clock=c)
            return
        if q and f=='execution' and '_end.' in p and q['path']!=p:
            if q['path'] == p.replace('_end.ban','_start.ban') and t-q['last']<.48:
                q.update(path=p,clock=c,dur=d,last=t,until=t+max(.15,d-c)+.25,control=ctrl)
            return
        if q and q['path']==p and t-q['last']<.55 and c>=q['clock']-.16 and c<=q['clock']+max(.55,t-q['last']+.3):
            dt=t-q['last'];dc=c-q['clock']
            if dt>.035 and dc>.005:q['clock_rate']=max(.25,min(1.,dc/dt))
            q.update(clock=max(c,q['clock']),last=t,control=ctrl)
            if not q['closed'] and dc>.001:
                # Slow motion stretches wall time while the clip is advancing.
                q['until']=max(q['until'],t+max(.15,d-c)+.28)
            self.grand_instances[p]=(t,q['clock'])
            return
        seen=self.grand_instances.get(p)
        if f in ('disarm','limb','arm','execution','ground_execution','shiv') and seen:
            # A stale second control can rewind during blend-out (full weight
            # in the 23:16 run). Do not reopen the same move on this sample.
            if 0 <= t-seen[0] < .32 and c < seen[1]-.16:return
        if seen and t-seen[0]<max(.8,d+.5) and c>.20 and c>=seen[1]-.15:return
        entry_limit=.38
        if f in ('arm','limb','disarm','execution','ground_execution','shiv'):
            entry_limit=min(1.,d*.65,marker(p,f,d)+.06)
        if c>max(.38,entry_limit) or t-self.grand_recent.get(p,-1e9)<.42:return
        if q and t-q['last']<.32 and q['path']!=p and w<.35:return
        if '_end.' in p:return
        if q and f=='shiv' and q['family']=='shiv' and '_into' in p and '_into' not in q['path'] and t-q['last']<.20 and not q['closed']:return
        if q:self._cancel(t,'new player animation')
        if self.interaction and self.interaction['fam']=='drink':self.stop_interaction(t,'combat animation')
        self.seq=self.long_move=self.clock_limb=self.procedural=self.melee=self.disarm=None
        stealth_rear=(f=='execution' and armed_rear(p) and not self.combat_open and not self._combat_context(t))
        self.authored_clips.clear();self.basic.clear();self.reset_weapon_chain();self.combat_hint_at=t
        cue=1.8 if stealth_rear else marker(p,f,d)
        self.grand_recent[p]=t;self.grand_instances[p]=(t,c)
        if f in ('wall','wallslam'):
            self.wall_closed_at.pop(p,None);self.wall_end_seen.pop(p.replace('_heavy_start.ban','_heavy_end.ban'),None)
        self.grand={'family':f,'path':p,'control':ctrl,'start':t-c,'clock':c,'dur':d,'last':t,'until':t+max(.15,d-c)+.28,'cue':cue,'hits':0,'closed':False,'contact':False,'opened':False,'landing':False,'gain_at':-1e9,'last_audio':-1e9,'last_impact':-1e9,'hum_resume':t,'fallback':None,'master':f=='shiv' and master_shiv(p),'fury_at_start':bool(self.fury)}
        self.grand['stealth_rear']=stealth_rear
        self.grand['armed_at']=t
        self.say('Grand sequence armed',family=f,path=p,clock=c,duration=d,cue=cue,source=row.get('source'),runtime_type=row.get('runtime_type'),control=ctrl)
        # Grab is normally immediately audible, but never allow missed audio to prevent
        # a recognized sequence from receiving its introductory controller pulse.
        if f=='dropkick':self._opening(t)
    def _observe_experiment(self,p,c,d,w,t):
        if w<.15:return
        n=leaf(p);prev=self.exp_seen.get(p);self.exp_seen[p]=(t,c)
        new=not prev or t-prev[0]>.55 or c<prev[1]-.18
        if kind(p) in ('exit','abandon'):
            if new:self.repair_exit_at=t;self.repair_start=None;self.repair_instance=None
        elif '/vehicle/' in p and 'seat_' in n and 'into' not in n and 'exit' not in n:self.repair_seat_at=t
        elif '/vehicle/' not in p and any(x in n for x in ('_gn_jog','_gn_run','_gn_walk','_gn_idle','_gn_navigation','_tr_jump','_tr_fall')):self.repair_onfoot_at=t
        if '2h_attack_' in n:
            self.weapon_attack_at=t
        if '2h_attack_heavy_smash' in n and 'breakage' not in n:
            q=self.heavy_ground
            if not q or q['path']!=p or c<q['clock']-.18 or t>q['until']:self.heavy_ground={'path':p,'until':t+max(.1,d-c)+.25,'used':False,'at':t,'last':t,'clock':c,'dur':d,'rate':1.,'target':1.06667,'confirmed':False}
            else:
                q=self.heavy_ground
                if q and q['path']==p:
                    dt=t-q['last'];dc=c-q['clock']
                    if dt>.035 and dc>.005:q['rate']=max(.25,min(1.2,dc/dt))
                    q.update(last=t,clock=max(c,q['clock']),dur=d,until=max(q['until'],t+max(.1,d-c)+.25))
        if 'kick_door_' in n:
            stage=n.rsplit('_',1)[-1].removesuffix('.ban')
            if stage=='abort':self.experiment.pop('door',None)
            elif stage in ('into','loop','end'):
                q=self.experiment.get('door')
                if not q or (new and stage=='into' and t-q['last']>.55):q={'closed':False,'last_hit':-1e9};self.experiment['door']=q
                q.update(last=t,stage=stage,until=t+max(.15,d-c)+.3)
        if 'ladder' in n and 'kick' in n:
            if new:self.experiment['ladder']={'until':t+max(.1,d-c)+.25,'used':False,'path':p}
        if 'interact_valve_' in n:
            stage='start' if '_into' in n else 'loop' if '_loop' in n else 'end' if '_end' in n else None
            if stage:
                q=self.experiment.get('valve')
                if new and stage=='end':
                    self.experiment.pop('valve',None);self.effects=[e for e in self.effects if e[4]!='Valve turn hill'];self.pulse(t,'Valve end jolt',(12,12,22,22),.045,.08,72)
                elif stage!='end':
                    if not q or q['stage']!=stage or new:q={'stage':stage,'start':t-c,'last_audio':-1e9};self.experiment['valve']=q
                    q.update(clock=c,dur=d,last=t)
        if 'squeeze_through' in n:
            # These clips are single traversal clips, not separately named loops.
            self.experiment['squeeze']={'clock':c,'dur':d,'last':t}
        if '/vehicle/' in p and 'shotgun' in n and ('shotgun_fire_' in n or 'shotgun_fp_fire_' in n) and new and c<=.35:
            self._vehicle_shot(t,'vehicle fire clip')
        if 'sigv_sniper_aim' in n:self.experiment['sniper_aim']={'last':t};self.sniper_context_at=t
        if new and any(x in n for x in ('topdog','brutality','shiv','takedown')):
            self.say('Entity test animation candidate',path=p,clock=c,duration=d)
    def _vehicle_shot(self,t,source):
        if t-self.last_vehicle_shot<.65:return
        self.last_vehicle_shot=t;self.pulse(t,'Vehicle shotgun shot',(100,100,100,100),.06,1,96);self.say('Vehicle shotgun candidate',source=source)
    def _sniper_shot(self,t):
        if t-self.last_sniper<.65:return
        self.last_sniper=t
        def shape(a):
            age=max(0,a-.06);v=cl(100*max(0,1-age/2.0)**1.1);m=cl(100*max(0,1-age/1)**1.1)
            return (v,v,m,m)
        self.effect(t,'Sniper game-event feedback',2.06,shape,96)
    def _repair_allowed(self,t):
        # A driving camera can remain live after exit. Require fresh positive occupancy,
        # and reject later on-foot/exit evidence, even if Chum continues repairing.
        positive=max(self.repair_seat_at,self.vehicle_at if self.vehicle is True else -1e9)
        negative=max(self.repair_exit_at,self.repair_onfoot_at,self.vehicle_at if self.vehicle is False else -1e9)
        return positive>negative and t-positive<1.0 and not self.repair_drive and not (self.speed is not None and t-self.speed_at<1.0 and self.speed>.6)
    def anim(self,row,t):
        names=[str(p).lower().replace('\\','/') for p in row.get('clip_paths',[])]
        c,d,w=(row.get('clock_s'),row.get('duration_s'),row.get('weight',1))
        if not all(isinstance(x,(float,int)) and math.isfinite(x) for x in (c,d,w)) or not 0<=c<=d+.05:return
        if w>=.025 and any('/mmax/' in p and 'throw_thunderstick_aim' in p for p in names):
            self.throw_aim_at=t
        # The observed 2.7s heavy clips can blend away at 1.3s. Their authored
        # rumble marker is 1.06667s. The fallback waits briefly for ID18 rather
        # than assuming 80% of the entire asset is a live impact.
        hg=self.heavy_ground
        if w<.15 and hg and not hg['used'] and hg['path'] in names and len(names)==1 and 0<=t-hg['last']<=.4 and c>=hg['clock'] and c>=hg['target']+.10 and t<=hg['until']:
            hg.update(clock=c,last=t,dur=d)
            self._ground_fallback(t,'authored marker passed at blend-out')
        if w<.025:return
        player=[p for p in names if '/mmax/' in p]
        if 0<=t-self.lt_edge_at<=1.35 and any('/vehicle/' not in p and kind(p)=='aim' for p in player):
            # Consume only this LT edge. Preserve authored and player-labelled landings.
            self.lt_used_at=max(self.lt_used_at,self.lt_edge_at)
            fallback=getattr(self,'lt_fallback',None)
            if fallback and fallback[0]==self.lt_edge_at:
                _,at,pending=fallback
                if self.pending_land is pending and pending and not pending[2]:
                    self.pending_land=None
                if self.jump_launch_at==at:self.jump_launch_at=-1e9
                if self.audio_jump_at==at:self.audio_jump_at=-1e9
                self.lt_fallback=None
        for p in player:
            if '2h_attack_' not in p or len(names)==1:self._observe_experiment(p,c,d,w,t)
            if 'wallcombo' in p or 'midhigh_combo' in p:self.wall_seen=t
            if 'attack_shotgun_execute_grab_end' in p and len(player)==len(names):
                prev=self.shot_end_seen.get(p);self.shot_end_seen[p]=(t,c)
                if c<=.38 and (not prev or t-prev[0]>.8 or c<prev[1]-.25):
                    if self.grand and not self.grand['closed']:self._cancel(t,'shotgun animation')
                    self.say('Shotgun execution firing context observed; waiting for shotgun_fire_ FMOD event',path=p,clock=c)
        families=[(p,f) for p in player if (f:=family(p))]
        # A reaction is corroboration only. No NPC-only admission.
        for p in names:
            if p in PAIR and self.debounce('grand_pair:'+p,t,.65):self.say('Paired animation observation',path=p,primary=PAIR[p]['primary'],active=(self.grand or {}).get('path'))
        if families and len(player)==len(names) and len({f for p,f in families})==1:
            p,f=families[0];self._arm(p,f,dict(row,weight=w),t)
        # Preserve noncombat/old approved weapon-ground execution, shield, jump etc.
        # Special stomp also needs the original species-specific context.
        remaining=[p for p in names if p not in PAIR and (not family(p) or family(p)=='stomp') and not any(x in p for x in ('parry','counter')) and kind(p) not in ('grab_into','shiv','shiv_other','shiv_reversal','limb','neck','suplex','generic','wall_start','wall_end')]
        if remaining or not names:super().anim(dict(row,clip_paths=remaining),t)
        # A held request may begin after the first observer sample of a clip.
        # Accept ongoing start/loop samples, not just new-control edges.
        if self.drink_down is True and not self.interaction:
            for p in player:
                k=kind(p)
                if k in ('interaction:drink:start','interaction:drink:loop'):
                    self.interaction_phase('drink',k.rsplit(':',1)[-1],t,d,combat='heal_combat' in p,clock=c)
                    break
    def start(self,key,k,p,t,clock,dur):
        if family(p) in ('disarm','barge') or k=='disarm':return
        if k=='melee' and self.grand:self._cancel(t,'dedicated melee execution')
        super().start(key,k,p,t,clock,dur)
    def _light_strike(self,t,name):
        segments=PROFILES['ply.camera.shake.light'][2]
        def light(a):
            ms=a*1000
            for length,*levels in segments:
                if ms<length:return tuple(levels)
                ms-=length
            return ZERO
        self.effect(t,name,sum(x[0] for x in segments)/1000,light,100)
    def _opening(self,t):
        q=self.grand
        if not q or q['opened']:return
        q['opened']=True;self.pulse(t,'Grand · opening jolt',(0,0,70,70),.055,.075,96)
    def _eligible(self,q,margin=.24):return q['clock']>=max(.12,q['cue']-margin)
    def _shiv_jolt(self,t,final=False):
        master=bool(self.grand and self.grand.get('master'))
        levels=((55,55,100,100) if final else (0,0,0,50)) if master else ((48,48,100,100) if final else (38,38,100,100))
        decay=(.250 if master else .200) if final else .030
        # Overlapping contacts use the per-channel maximum until each expires.
        self.effect(t,'Grand · shiv accent'+(' final' if final else ''),.075+decay,lambda a:tuple(cl(v*(1 if a<.028 else .5 if a<.045 else 1 if a<.075 else max(0,1-(a-.075)/decay))) for v in levels),100)
    def _completion_candidate(self,q,t,reason):
        # Only these scoped alternate signals get a short grace period; a named
        # Fury gain can close immediately. Do not postpone on repeated cues.
        if q.get('completion_due') is None:
            q['completion_due']=t+.16;q['completion_reason']=reason
            self.say('Alternate completion pending',family=q['family'],reason=reason)
    def _shiv_complete(self,t,reason):
        q=self.grand
        if not q or q['closed']:return
        q['closed']=True;q['gain_at']=t;q['hits']+=1;q['last_impact']=t;q['completion_due']=None
        self._shiv_jolt(t,True);q['final_audio_used']=True
        self.say('Grand shiv completion',reason=reason,path=q['path'],clock=q['clock'])
    @staticmethod
    def _flying(q):
        return q['family']=='arm' and 'flying_armbar' in q['path']
    @staticmethod
    def _armbar(q,t):
        # Preview v3. The closing impact remains driven by the game's contact.
        age=max(0,t-q['start'])
        if 'landed_at' not in q:
            if age<1.3:
                v=20 if age<.5 else round(20+60*(age-.5)) if age<1 else round(50*(1.3-age)/.3)
                return v,v,35 if age<.15 else 0,35 if .15<=age<.30 else 0
            if q['clock']<1.575:return ZERO
            q['landed_at']=t
        a=max(0,t-q['landed_at'])
        pressure=round(10+55*min(1,a/.825)**1.25)
        thud=round(60*min(1,max(0,(.165-a)/.11)))
        beat=80 if .110<=a<.825 and (a-.110)%(1/3)<.045 else 0
        return pressure,pressure,max(thud,beat),thud
    def _limb_final(self,t):
        # One continuous authored close: alternating impulse-trigger accents,
        # both triggers peak as the main-motor bone-break impact opens, then the
        # triggers fade while the main impact carries a long necksnap-like decay.
        self.effects=[e for e in self.effects if e[4]!='Grand · limb audio texture']
        def shape(a):
            if a<.035:return (55,0,0,0)
            if a<.070:return (0,75,0,0)
            if a<.115:
                x=(a-.070)/.045
                return (100,100,cl(100*x),cl(100*x))
            if a<.145:
                x=(a-.115)/.030
                v=cl(100*(1-x))
                return (v,v,100,100)
            if a<.200:return (0,0,100,100)
            p=min(1,max(0,(a-.200)/.650));v=cl(100*(1-p)**1.1)
            return (0,0,v,v)
        self.effect(t,'Grand · limb bone-break final',.85,shape,100)
    def _close(self,t,why):
        q=self.grand
        if not q or q['closed']:return
        f=q['family'];q['closed']=True;q['hits']+=1;q['last_impact']=t;q['fallback']=None
        if f in ('wall','wallslam'):self.wall_closed_at[q['path']]=t
        q['completion_due']=None
        self.say('Grand closing impact',family=f,reason=why,clock=q['clock'],path=q['path'],
                 cue=q['cue'],since_last_sample_ms=round(1000*(t-q['last'])))
        # German suplex alternates sides before the simultaneous close.
        if f=='fury_suplex':
            def suplex(age):
                if age < .120:return (82,0,100,0)
                if age < .240:return (0,82,0,100)
                return (cl(100*(1-max(0.,age-.325)/.620)),)*4
            self.effect(t,'Grand · Suplex alternating jolt',.945,suplex,100)
        elif f in LONG:self.pulse(t,'Grand · four-motor thud',(85,85,100,100),.085,.62,100)
        elif f=='dropkick':self.pulse(t,'Grand · dropkick landing',(0,0,55,55),.07,.40,100);q['landing']=True
        elif f in ('arm','disarm'):
            self.effects=[e for e in self.effects if e[4]!='Grand · limb audio texture']
            # Keep the opposing pairs and the gap intact even during the last
            # frames of an earlier effect. The decay yields to the next hit.
            self.effect(t,'Grand · '+f+' opposing bursts and final impact',.200,opposing_finish,102)
            self.effect(t,'Grand · '+f+' decay',.320,lambda a:opposing_finish(a+.200),100,delay=.200)
        elif f=='limb':self._limb_final(t)
        elif f in ('execution','ground_execution'):
            decay=.430 if f=='ground_execution' or why=='armed rear timing' else .650
            self.effect(t,'Grand · execution/counter closing',.085+decay,
                        lambda age:execution_finish(age,decay),100)
        elif f in ('stomp','superman','ground_kick'):
            levels=(100,100,100,100) if f!='ground_kick' else (65,65,82,82)
            if f!='superman' and not q.get('fury_at_start'):levels=tuple(cl(v*.8) for v in levels)
            self.pulse(t,'Grand · heavy impact',levels,.07,.50,100)
        elif f=='wallslam':self.pulse(t,'Grand · wall slam',(38,38,100,100),.085,.47,100)
        elif f=='chain' and 'elbowdrop' in q['path']:self.pulse(t,'Grand · elbow impact',(0,0,95,95),.065,.405,100)
        elif f in ('wall','wall_combo'):pass # normal wall sequence has no added haptics
        elif f=='clothesline':self.pulse(t,'Grand · clothesline',(100,100,100,100),.07,.50,100)
        else:self.pulse(t,'Grand · chain impact',(0,0,78,85),.065,.22,100)
    def audio(self,row,t):
        if row.get('result')!=0 or row.get('paused') or row.get('identity_route') not in ('event_getInfo','sound_getName'):return
        n=leaf(row.get('name'));a,player,_=identity(row.get('name'));q=self.grand
        if n=='sniper_fire_plr' and row['identity_route']=='event_getInfo':
            if (self.sniper_context_at>self.sniper_context_off and t-self.sniper_context_at<20 and not self.grand
                    and 0<=t-getattr(self,'sniper_press',-1e9)<=.30):
                self._sniper_shot(t);self.say('Sniper player audio accepted')
            return
        door=self.experiment.get('door')
        if n in ('doors_kick_open','doors_kick_open_crash') and row['identity_route']=='event_getInfo':
            if door and t<=door['until'] and not door['closed']:
                count=strikes.strike(door.get('count',0),t-door['last_hit'])
                if n.endswith('_crash'):door['closed']=True
                if count:
                    door.update(count=count,last_hit=t)
                    self.effect(t,'Door kick',.57,lambda a:strikes.shape(count,a),90)
            return
        ladder=self.experiment.get('ladder')
        if ladder and not ladder['used'] and t<=ladder['until'] and n in ('ladder_kickdown','ladder_kickdown_down','snd.ladder_kickdown'):
            ladder['used']=True;self.pulse(t,'Ladder kick impact',(0,0,50,65),.06,.19,72);return
        valve=self.experiment.get('valve')
        if valve and valve['stage']=='loop' and t-valve['last']<.6 and (n=='plr_interaction_valve_loop' or re.fullmatch(r'snd_plr_interaction_valve_loop_0[1-5]',n)):
            if t-valve['last_audio']>.24:
                valve['last_audio']=t;self.effect(t,'Valve turn hill',.45,lambda a:(cl(5+12*math.sin(math.pi*a/.45)),)*2+(0,0),72)
            return
        if self.heavy_ground and t<=self.heavy_ground['until'] and not self.heavy_ground['used'] and n in ('snd_weapon_hit_ground_heavy','weapon_hit_ground_heavy'):
            self._ground_fallback(t,'scoped ground audio');return
        if (n=='plr_foley_evade' and row['identity_route']=='event_getInfo') or (n.startswith('snd_max_evade_roll_') and row['identity_route']=='sound_getName'):
            if self.interaction and self.interaction['fam']=='drink':self.stop_interaction(t,'evade audio')
            # Output and duplicate arbitration are handled by approved_actions.Evade.
            return
        if (re.search(r'(^|_)heal(?:ing)?(?:_|$)',n) or any(x in n for x in ('health_drink','drink_health','cantine_drink','canteen_drink'))) and not any(x in n for x in ('watertap','water_tap','watersource','fill_canteen')):
            if n.startswith(('plr_','snd_max_','snd_plr_')) and any(x in n for x in ('stop','end','interrupt','close')):self.stop_interaction(t,'confirmed drink stop audio')
            elif n.startswith(('plr_cantine_drink','plr_canteen_drink','plr_drink_health','snd_max_health_drink','snd_plr_cantine_drink')) and t-self.drink_tap_at>.8:
                self._drink_start(t,self.combat_open or self._combat_context(t),source='audio '+n,loop='loop' in n)
            return
        if 'watertap' in n or 'water_tap' in n:self.drink_tap_at=t
        if n in CREATURES:
            self.stomp_sound=(t,n)
            if q and q['family']=='stomp' and not q['closed']:self._cancel(t,'species-specific stomp')
            self._creature(t,n);return
        # A jerrycan uses the same vocal samples. Actual release clips still work independently.
        if 'jerrycan' in n and n.startswith(('plr_','snd_plr_')):self.throw_aim_at=-1e9
        if re.fullmatch(r'excl_ogc_max_thunderstick_throw_0[1-6]',n) and not self.inside(t):
            if 0<=t-self.throw_aim_at<=.65:self._throw(t,'aim plus player audio')
            elif t-self.throw_at>.9:self.say('Shared throw voice ignored',name=n)
        # No shared explosion audio can start an effect; require a recent owned throw
        # and explicit thunderstick explosion spelling, not a generic explosion sample.
        if a in ('launch','landing','retract'):
            if a=='launch' and (player or t-self.jump_request_at<.45):self.jump_launch_at=t
            if a=='landing' and q and q['family']=='dropkick':
                if q['contact'] and q['clock']>=max(.80,q['cue']+.15):self._close(t,'player landing audio')
                return
            recovered=False
            if a=='landing' and not player and t-self.jump_launch_at>2:
                if self.lt_edge_at>self.lt_used_at and 0<=t-self.lt_edge_at<=1.35 and t-self.barge_at>.4 and not (t-self.seat_at<.55 and self.seat_at>self.onfoot_at):
                    self.jump_launch_at=t;self.audio_jump_at=t;recovered=True
                else:return
            previous=self.pending_land
            Full.audio(self,row,t)
            if recovered:
                self.lt_fallback=(self.lt_edge_at,t,self.pending_land if previous is None else None)
            if a=='landing' and self.pending_land:self.lt_used_at=max(self.lt_used_at,self.lt_edge_at)
            return
        if not q or not self._fresh(q,t):return
        f=q['family'];event=row['identity_route']=='event_getInfo'
        # The captured bat-disarm clips share this victim-impact FMOD event.
        # Keep it scoped to the active bat-disarm animation and its authored
        # contact window; the same event must not close unrelated combat moves.
        if (f=='disarm' and 'parry_disarm_bat' in q['path'] and event and
                n=='npc_addons_foley_impact' and not q['closed'] and
                .85<=q['clock']<=1.45):
            self._close(t,'bat disarm FMOD npc_addons_foley_impact');return
        if f in LONG and not q['closed'] and n=='plr_attack_grab' and q['clock']<.45 and event:self._opening(t);return
        if f=='shiv' and ('shiv' in n or 'knife' in n) and not n.startswith(('excl_','snd_scav_','snd_npc_','npc_','scav_')) and not any(x in n for x in ('takehit','hitreact','attack_shiv_swish')) and any(x in n for x in ('hit','stab','slice','draw','pullout','woosh','whoosh','givehit')):
            if t-q['last_audio']<.10:return
            if q['closed'] and (t-q['gain_at']>.18 or q.get('final_audio_used')):return
            if q['closed']:q['final_audio_used']=True
            self.say('Grand shiv audio accepted',name=n,closed=q['closed'],clock=q['clock'])
            q['last_audio']=t;q['hum_resume']=t+.105+.15/max(.25,q.get('clock_rate',1.));self._shiv_jolt(t,q['closed']);return
        if f in ('arm','limb') and not q['closed']:
            if self._flying(q):
                if 'bodyfall' in n and q['clock']>=1.1:q.setdefault('landed_at',t)
            elif (any(x in n for x in ('break','crack','woosh','whoosh','swish','snap','swoosh','bodyfall','struggle','attack_grab'))
                  and not any(x in n for x in ('breakout','glass','weapon_break','vehicle','door_','breakage'))
                  and t-q.get('rise_at',-1e9)>=.09):
                q['rise_at']=t
                self.say('Limb pressure reset',name=n,clock=q['clock'])
        if q['closed']:return
        body=any(x in n for x in ('bodyfall','body_ground_impact','ground_impact','body_floor','fall_on_floor'))
        if f in LONG and body and self._eligible(q,.12):self._close(t,'scoped ground audio');return
        if f=='dropkick' and body and q['contact'] and q['clock']>=max(.80,q['cue']+.15):self._close(t,'scoped bodyfall');return
        if f in ('stomp','ground_kick') and ('stomp' in n or 'kick' in n) and ('plr' in n or 'fury' in n) and self._eligible(q,.22):self._close(t,'scoped player audio')
    def event(self,row,t):
        n=str(row.get('name','')).lower();typ=row.get('type');cid=str(row.get('id'));q=self.grand
        d=row.get('details') or {}
        if typ=='game_event' and n=='signature_sniper_rifle.show':self.sniper_context_at=t
        if typ=='game_event' and n in ('deactivate_sniper_exploration_cam','disable_sniper_mode_camera'):self.sniper_context_off=t
        if typ=='game_event' and (n.startswith(('cam.activate.','cam.deactivate.','onground.camera.coordinator.')) or n=='ply.camera.combat.dramatic.start'):
            if 'wasteland.melee' in n:self.camera_observed=n.startswith('cam.activate')
            self.say('Camera context observation',name=n,combat_open=self.combat_open,camera_melee_candidate=self.camera_observed)
        if typ=='player_vehicle_candidate' and d.get('inside') is False:
            self.repair_exit_at=t;self.repair_start=None;self.repair_instance=None
        if typ=='game_event' and n in ('ply.counter.ready','ply.limb_breaking_counter.ready'):
            perfect=n=='ply.limb_breaking_counter.ready'
            if perfect and t-self.last_perfect>=.4:
                self.last_perfect=t
                self.effects=[e for e in self.effects if e[4]!='Normal counter confirmation']
                self.pulse(t,'Perfect parry confirmation',(100,100,0,0),.4,0,101)
            elif not perfect and t-self.last_counter_ready>=.4 and t-self.last_perfect>=.4:
                self.last_counter_ready=t
                self.pulse(t,'Normal counter confirmation',(50,50,0,0),.4,0,101)
        if typ=='game_event' and n=='shotgun.fired' and self.inside(t):self._vehicle_shot(t,'shotgun.fired + vehicle context')
        if typ=='game_event' and n=='sniper.fired':self._sniper_shot(t)
        # RPM/gear telemetry remains observable but cannot drive custom output.
        if typ=='weapon_signal_candidate' and n=='arbiter_vehicle_state':return
        # Keep old event handling for vehicle, shield, jump and original weapon ground execution.
        if n=='ply.on.damage':
            if q and not q['closed']:self._cancel(t,'player damage')
            # Incoming damage output belongs to native feedback.
        if typ=='combat_move' and cid in ('0','1','4','5','6','7','8','14','17','18','25','26','31','36') and self.interaction and self.interaction['fam']=='drink':self.stop_interaction(t,'player combat action')
        interrupted=(typ=='combat_move' and cid in ('28','34')) or n in ('ply.on.damage','ply.parry.failed')
        if interrupted:
            # ID 34 can be emitted between the first and second melee gains.
            # Preserve the short follow-through of an already confirmed pair.
            if self.melee and (cid!='34' or not self.melee['hits']):
                self.melee=None
            if q and not q['closed'] and (cid=='28' or
                    q['family'] in ('execution','ground_execution','limb','arm','disarm','shiv')):
                self._cancel(t,'combat ended or interrupted')
        # Named gains and their adjacent telemetry reports are one logical boundary.
        q=self.grand
        gain=typ=='game_event' and n in GAINS
        if q and not q['closed'] and not self._fresh(q,t):
            self._cancel(t,'stale animation before event')
            q=None
        if gain:
            self.say('Fury gain observed',name=n,active_family=q['family'] if q else None,
                     clip=leaf(q['path']) if q else None,clock=q['clock'] if q else None,
                     already_closed=bool(q and q['closed']),melee_active=bool(self.melee))
        id_close=typ=='combat_move' and ((cid=='15' and q and q['family'] in (*LONG,'dropkick','clothesline','stomp','ground_kick')) or (cid=='16' and q and q['family'] in ('execution','ground_execution')) or (cid=='31' and q and q['family']=='shiv'))
        # Scoped hit signals, not Fury rewards. Camera shake is a verified proxy,
        # not a unique hit event; use only for a recognized chain near its marker.
        f=q['family'] if q else None
        shake=typ=='game_event' and n in ('ply.camera.shake.light','ply.camera.shake.medium','ply.camera.shake.heavy')
        chain_hit=f in CHAIN and ((typ=='combat_move' and cid in ('0','1','4','5','6','7','8') and self._eligible(q,.28)) or (shake and self._eligible(q,.28)))
        # Only the approved Wall Slam uses the shared wall contact IDs. Normal
        # wall-combo strikes and the one-off final candidate stay silent here.
        wall_hit=f=='wallslam' and typ=='combat_move' and cid in ('23','24')
        if q and not q['closed'] and t<=q['until'] and t-q['last_impact']>.18 and (chain_hit or wall_hit):
            self._close(t,'scoped hit '+(n or cid))
        if q and not q['closed'] and t<=q['until']:
            if f=='disarm' and typ=='combat_move' and cid=='36':
                q['disarm_confirmed']=True
                self.say('Disarm progress event',clock=q['clock'])
            elif (f in ('arm','limb') and typ=='combat_move' and cid=='22'
                  and CONTACTS.get(q['path'],(None,))[0]==LIMB_ACTION
                  and abs(q['clock']-q['cue'])<=.30):
                # A simultaneous gain has first choice. Only this marked,
                # actively playing counter may use the paired impact ID.
                if q.get('completion_due') is None:
                    q.update(completion_due=t+.060,completion_reason='marked counter contact 22')
            elif f=='superman' and ((typ=='combat_move' and cid in ('1','14','32')) or
                  (typ=='game_event' and n=='ply.camera.shake.critical')) and .24<=q['clock']<=1.05:
                self._close(t,'scoped Superman hit '+(n or cid))
            elif f in ('stomp','ground_kick') and typ=='combat_move' and cid in ('25','26'):
                self._close(t,'scoped ground contact '+cid)
            elif f in ('stomp','ground_kick') and ((typ=='combat_move' and cid=='14' and self._eligible(q,.24)) or (shake and self._eligible(q,.18)) or (typ=='game_event' and n=='ply.camera.shake.critical' and self._eligible(q,.18))):
                if f=='stomp' and typ=='game_event' and n=='ply.camera.shake.medium':
                    q.setdefault('species_due',t+.075)
                else:self._close(t,'scoped ground impact')
        if q and not q['closed'] and f not in CHAIN|WALL and (gain or id_close) and t<=q['until'] and t-q['last_impact']>.12:
            f=q['family']
            if f=='shiv':
                if '_into' not in q['path']:
                    self._shiv_complete(t,n or ('combat ID '+cid))
            elif f=='dropkick' and self._eligible(q,.24):
                if not q['contact']:q['contact']=True;q['last_impact']=t;self.pulse(t,'Grand · dropkick contact',(0,0,95,95),.055,.035,100)
            elif f=='fury_throw' and self._eligible(q,.10):
                # Give ground audio priority; allow Fury gain as slightly delayed fallback.
                q['fallback']=t+.18;q['last_impact']=t
            elif f=='clothesline':pass # retain its approved authored timing
            elif f in ('arm','limb','disarm','superman','stomp','ground_kick'):
                # Current scoped gains are authoritative even if the observed
                # animation clock lags behind the catalogue hit marker.
                if gain:self._close(t,n)
            elif f in ('ground_execution','execution') or self._eligible(q,.25):
                self._close(t,n or ('combat ID '+cid))
        # Ignore generic kill-outcome signals for custom timing, keep base context updated.
        super().event(row,t)
        if typ=='combat_move' and cid in ('17','18') and self.heavy_ground and t<=self.heavy_ground['until']:self.heavy_ground['used']=True
        self.basic.clear() # legacy ordinary strike and telegraph layer disabled
    def _ground_fallback(self,t,source):
        q=self.heavy_ground
        if not q or q['used'] or not self._weapon_scope(t):return
        if t-self.weapon_chain_at<.18:
            q['used']=True;return
        q['used']=True
        self.ground_issued_at=t
        self.pulse(t,'Heavy ground contact fallback',(0,0,58,72),.065,.32,66)
        self.say('Heavy ground contact accepted',source=source,clock=q['clock'],duration=q['dur'])
    def _weapon_scope(self,t):
        onfoot=(0<=t-self.weapon_attack_at<=.55 and self.seat_at<self.weapon_attack_at)
        if self.inside(t) and not onfoot:
            self.say('Weapon output rejected',reason='vehicle without recent on-foot weapon clip');return False
        if self.grand and self.grand['closed'] and onfoot and self.weapon_attack_at>self.grand['last_impact']+.20:
            self.grand=None
        if self.grand or self.authored_claim(t):
            self.say('Weapon output rejected',reason='protected sequence');return False
        return True
    def weapon_chain_hit(self,i,t,hit_count=None):
        if not self._weapon_scope(t):return
        if i==18 and 0<=t-self.ground_issued_at<.35:return
        if t-self.weapon_chain_at<.055:return
        if t-self.weapon_chain_at>=2:self.weapon_chain=0
        self.weapon_chain=min(5,self.weapon_chain+1);self.weapon_chain_at=t;self.weapon_chain_count=hit_count
        gain=1+.16*(self.weapon_chain-1);levels=(0,0,cl((58 if i==18 else 43)*gain),cl((72 if i==18 else 55)*gain))
        self.effects=[e for e in self.effects if e[4]!='Grand weapon impact'];self.pulse(t,'Grand weapon impact',levels,.065 if i==18 else .045,(.32 if i==18 else .23)*(1+.07*(self.weapon_chain-1)),66)
        self.say('Grand weapon chain step',step=self.weapon_chain,id=i,multiplier=gain)
    def tick(self,t):
        dq=self.interaction
        if dq and dq['fam']=='drink':
            if self.drink_down is not True:self.stop_interaction(t,'drink button released')
            elif self.melee or self.grand and not self.grand['closed']:self.stop_interaction(t,'combat sequence')
            elif t>dq['deadline']:self.stop_interaction(t,'loop confirmation expired')
        # The parent resets the hit chain on a vehicle candidate. Preserve it
        # only during fresh on-foot weapon playback and before inactivity expiry.
        chain=(self.weapon_chain,self.weapon_chain_at,self.weapon_chain_count)
        keep_chain=bool(chain[0] and t-chain[1]<2 and self.inside(t) and 0<=t-self.weapon_attack_at<=.55 and self.seat_at<self.weapon_attack_at)
        super().tick(t)
        if keep_chain and not self.weapon_chain:self.weapon_chain,self.weapon_chain_at,self.weapon_chain_count=chain
        if not self._repair_allowed(t):
            self.repair_start=None
        hg=self.heavy_ground
        if hg and not hg['used'] and t<=hg['until']:
            gap=t-hg['last'];target=hg['target']+.12
            # Require a sample close to the authored marker; a short projection
            # covers sparse observations, never an unobserved full-clip timer.
            if 0<=gap<=.22 and hg['clock']>=hg['target']-.12 and hg['clock']+gap*hg['rate']>=target:
                self._ground_fallback(t,'authored heavy impact marker + hit grace')
        for k in ('valve','squeeze'):
            x=self.experiment.get(k)
            if x and t-x['last']>.55:
                self.experiment.pop(k,None)
                if k=='valve':self.effects=[e for e in self.effects if e[4]!='Valve turn hill']
        m=self.melee
        if m and m['hits']==1 and m.get('native_due',math.inf)<=t<=m['deadline']:
            self.pulse(t,'Melee Fury impact 2',self.td((38,38,100,100)),.055,.34,99)
            self.melee=None
        q=self.grand
        if not q:return
        f=q['family'];age=t-q['start'];fresh=self._fresh(q,t)
        if f=='dropkick' and not q['closed'] and not q['contact'] and fresh and t>=q.get('kick_due',math.inf):
            q['contact']=True
            q['last_impact']=t
            self.pulse(t,'Grand · dropkick contact',(0,0,95,95),.055,.035,100)
        if (not q['closed'] and fresh and t>=q.get('native_due',math.inf)
                and q.get('completion_due') is None and q['fallback'] is None
                and not (f=='stomp' and 'species_due' in q)):
            if f=='shiv':self._shiv_complete(t,'native final fallback')
            else:self._close(t,'native final fallback')
        if (q.get('stealth_rear') and not q['closed'] and fresh and 0<=t-q['last']<.19
                and t-q['start']>=1.8 and not any(q.get(k) for k in ('native_due','completion_due','fallback'))):
            self._close(t,'armed rear timing')
        if not q['closed'] and f=='stomp' and t>=q.get('species_due',math.inf) and fresh:
            self._close(t,'shared stomp after creature check')
        if f in LONG and not q['opened'] and age>=.11 and fresh:self._opening(t)
        if not q['closed'] and f=='clothesline' and q['clock']>=.51667-.035 and fresh:self._close(t,'original authored timing')
        if not q['closed'] and f in ('fury_suplex','fury_fireman','fury_piledriver') and q['clock']>=q['cue']+.14 and fresh:
            self._close(t,'authored impact timing fallback')
        if not q['closed'] and q['fallback'] is not None and t>=q['fallback'] and fresh:self._close(t,'delayed Fury cue fallback')
        if not q['closed'] and q.get('completion_due') is not None and t>=q['completion_due'] and fresh:
            reason=q['completion_reason'];q['completion_due']=None
            if f=='shiv':self._shiv_complete(t,reason)
            else:self._close(t,reason)
        if f=='wallslam' and not q['closed'] and q['clock']>=q['dur']-.08 and fresh:self._close(t,'Wall Slam animation completion fallback')
        if not q['closed'] and fresh and t<q.get('native_due',-math.inf):return
        if f in ('wall','disarm') and not q['closed'] and q['clock']>=q['dur']-.08 and fresh:
            q['closed']=True;self.say('Animation ended without confirmed impact',family=f,path=q['path'],clock=q['clock'])
        if f in CHAIN|WALL and not q['closed'] and q['clock']>=q['dur']-.055:
            q['closed']=True;self.say('Finisher hum ended at clip completion without hit',family=f)
        if not fresh:
            # Keep a completed effect's decay, but never manufacture a late impact
            # after an interrupted playback.
            self.say('Grand animation lease released',family=f,closed=q['closed'],clock=q['clock']);self.grand=None
            if not q['closed']:self._clear_buildup()
    def reservation(self,t):return super().reservation(t)+(['Grand sequence including protected silence'] if self.grand else [])
    def sample(self,t):
        q=self.grand;v=0
        if not self._repair_allowed(t):self.repair_start=None
        valve=self.experiment.get('valve');sq=self.experiment.get('squeeze');temp=[]
        if valve and t-valve['last']<.55:
            if valve['stage']=='start':
                v0=cl(5+5*min(1,valve['clock']/max(.05,valve['dur'])))
                temp.append((t,.001,lambda a,v0=v0:(v0,v0,0,0),70,'Valve start temporary'))
        if sq and t-sq['last']<.55 and .15<sq['clock']<sq['dur']-.15:
            from food25 import bugs
            # Loop the steady portion, reserving the quieter tail for the exit.
            elapsed=max(0,int((sq['clock']-.15)*1000))
            remaining=max(1,int((sq['dur']-.15-sq['clock'])*1000))
            vals=bugs[len(bugs)-remaining if remaining<=900 else elapsed%3063]
            temp.append((t,.001,lambda a,vals=vals:vals,34,'Squeeze temporary'))
        self.effects.extend(temp)
        if q and not q['closed']:
            f=q['family'];age=max(0,t-q['start']);r=min(1,age/max(.2,q['cue']))
            if f in ('fury_throw','dropkick'):v=5+15*age if age<1 and not q['contact'] else 0
            elif f in LONG:v=5+15*r
            elif f=='wallslam':v=12*r
            elif f=='shiv' and t>=q['hum_resume']:
                elapsed=max(0,t-q['hum_resume']);v=5+15*min(1,elapsed/.75)
            elif f=='disarm':v=5
            elif f in ('arm','limb'):v=3+47*min(1,max(0,t-q.get('rise_at',q['armed_at']))/2)
            elif f in ('ground_execution','execution'):v=5+5*r
            elif f=='chain_rise':v=5+10*r
        if q:
            levels=self._armbar(q,t) if not q['closed'] and self._flying(q) else (cl(v),cl(v),0,0)
            e=(t,.001,lambda a:levels,92,'Grand temporary hum');self.effects.append(e)
            out=super().sample(t);self.effects=[x for x in self.effects if x is not e and not any(x is y for y in temp)];return out[0],True
        custom,claim=super().sample(t)
        self.effects=[x for x in self.effects if not any(x is y for y in temp)]
        self.basic.clear();self.drive_claim=False
        return custom,claim
    def _basic_active(self,t):return False
    def native(self,l,r,t):
        on=bool(l or r)
        if not on:self.native_run=False;self.native_eligible=False
        elif not self.native_run:
            self.native_run=True;self.native_eligible=not bool(self.reservation(t)) and not self._basic_active(t) and not self.drive_claim and not self.last_mix_claim
        elif self.reservation(t) or self._basic_active(t) or self.drive_claim:self.native_eligible=False
        super().native(l,r,t)
    def mix(self,t,custom,claim):
        self.last_mix_claim=bool(claim)
        if claim:
            if self.native_run:self.native_eligible=False
            return tuple(custom),'custom'
        stamp,l,r=self.native_last
        if not self.native_enabled:return ZERO,'native disabled'
        if not self.native_eligible or t-stamp>.25:return ZERO,'native disqualified/waiting'
        return (0,0,cl(l*100/65535),cl(r*100/65535)),'native fresh'
