"""Isolated Test 14 action state machines. Four channels: LT RT L R."""
import math,re
LIMB_CUES={'sk012_mmax_fby_cu_parry_perf_windmill_counter_armbreak.ban': [0.66667], 'sk012_mmax_fby_cu_parry_perfect_counter_throw_knee_arm.ban': [1.26667], 'sk012_mmax_fby_cu_parry_perfect_flying_armbar.ban': [2.33333], 'sk012_mmax_fby_cu_parry_perfect_throw_knee_arm_v2.ban': [1.13333], 'sk012_mmax_fby_cu_perfect_parry_armbar_v2.ban': [0.8]}
ZERO=(0,0,0,0)
# These are opaque resource fingerprints, NOT confirmed Max animation names.
JUMP_FP={
'b077bd0474c7de47b04124f0db387460eb3571d4a8d03cd2f4ccaa1e099cf910':.63333,
'4db4100e5d812b8620ebf8e3e414f101d1e48fdd11c1b565cc30aa554d2b0816':1.23333,
'7a4b76db63688cd0c956229c00ef77563d51e9d48bf59ca331d7c57ff1fef9f4':.83333}
ROUTINE=('gn_idle_relax','gn_idle_alert','gn_run_relax','gn_walk_relax','gn_jog_relax','gn_sprint','gn_navigation')
def routine_path(p):
    return '/mmax/' in p and any(x in p for x in ROUTINE) and not any(x in p for x in ('jump','land','evade','sprint_barge','charge'))


def cl(v,hi=100):return int(round(max(0,min(hi,v))))

def kind(p):
    n=p.rsplit('/',1)[-1]
    chum='/chumbucket/' in p
    mx='/mmax/' in p
    if chum:
        if 'harpoon_equip' in n:return 'equip_into' if 'into' in n else 'equip'
        if 'harpoon_fire_' in n:return 'fire'
        if 'harpoon' in n and ('reelin' in n or 'retract' in n):return 'reelin'
        if 'harpoon' in n and 'reload' in n:return 'reload'
        if 'hood_repair_to_trunk_braced' in n or 'trunk_braced_to_hood_repair_fire_exit' in n:return 'repair_exit'
        if 'trunk_braced_to_hood_repair' in n and not any(x in n for x in ('_loop','_exit','_s000')):return 'repair_enter'
        if 'hood_repair_idle' in n:return 'repair'
        return ''
    if 'genr_fby_gr_jump_short_fwd' in n:return 'jump_shared'
    if not mx:return ''
    if 'flashlight_onoff' in n:return 'flashlight'
    if n in LIMB_CUES:return 'limb'
    if 'react_parry_perf_stompkick_l_counter' in n:return 'limb'
    if 'combat_perfect_parry_vs_kick_ankle_break' in n:return 'limb'
    if 'necksnap' in n and '_end.' in n:return 'neck_end'
    if 'fury_clothesline' in n and 'into' not in n:return 'clothesline'
    if 'critical_floored' in n and ('stomp' in n or 'kick' in n):return 'creature_watch'
    if any(x in n for x in ('heal_combat','heal_relaxed','watersource_fill_canteen_low','watersource_fill_canteen_tap','jerrycan_pour','zipline')):
        fam=next((f for a,f in [('heal_combat','drink'),('heal_relaxed','drink'),('watersource_fill_canteen_low','water_low'),('watersource_fill_canteen_tap','water_tap'),('jerrycan_pour','fuel'),('zipline','zipline')] if a in n),'')
        if fam=='zipline':
            if 'jump_off' in n:return 'interaction:'+fam+':end'
            if 'jump_enter' in n:return 'interaction:'+fam+':start'
            if 'idle_legs_' in n and '_add' not in n:return 'interaction:'+fam+':loop'
            return ''
        phase='start' if any(a in n for a in ('_start','_into')) else 'loop' if '_loop' in n else 'end' if any(a in n for a in ('_end','_stop')) else ''
        return 'interaction:'+fam+':'+phase if phase else ''
    if 'stomp_low_object_end' in n:return 'low_object_stomp'
    if 'fall_roll_land' in n and 'into' not in n:return 'land_roll'
    if any(x in n for x in ('fury_suplex','fury_piledriver','fury_fireman','fury_throw')) and 'into' in n:return 'grab_into'
    if 'wallcombo_heavy' in n:
        return 'wall_start' if '_start' in n else 'wall_end' if '_end' in n else ''
    if 'into' not in n:
        if 'reversal_shiv' in n or 'combat_counter_disarm_shiv' in n:return 'shiv_reversal'
        if 'superman' in n and 'attack_heavy' in n:return 'superman'
        if 'weapon' not in n and 'disarm' not in n and any(a in n for a in ('armbreak','armbar','throw_knee_arm','perfect_parry','parry_perfect','parry_perf_windmill_counter')) and 'mmax' in n and not any(a in n for a in ('_start','_end','idle','react')):return 'neck'
        if 'shiv' in n and 'combat_shiv_' in n and '_kill' in n:return 'shiv'
        if ('shiv' in n and any(a in n for a in ('execution','critical','kill','finisher'))) or 'brutality_knife' in n:return 'shiv_other'
    if 'abandon_driverside' in n:return 'abandon'
    if '_vg_exit_' in n:return 'exit'
    if 'fetal_pose_v1' in n:return 'fetal'
    if 'getup_facedown_combat' in n:return 'getup'
    if 'seat' in n and 'hit_react' in n:return 'seat_hit'
    if 'fall_' in n and '_land' in n and 'into' not in n:
        for s in ('medium','heavy','critical'):
            if 'fall_'+s+'_land' in n:return 'land_'+s
        return 'land_light'
    if '_tr_jump_in_place_lf' in n or '_tr_jump_fwd_lf' in n:return 'jump'
    if 'attack_shotgun_shoot_' in n:return 'shot'
    if 'shotgun' in n and 'aim' in n:return 'aim'
    if 'shield_shatter' in n and 'into' not in n:return 'shield'
    if 'into' in n:return ''
    if '2h_critical_kneeling_' in n and any(t in n for t in ('front','back')):return 'melee'
    if 'shiv' in n and ('standing_front_kill' in n or 'kneeling_front_kill' in n):return 'shiv'
    if 'fury_dropkick' in n:return 'dropkick'
    if 'heavy_elbowdrop' in n:return 'elbow'
    if 'necksnap' in n and not '_end.' in n:return 'neck'
    if any(x in n for x in ('fury_suplex','fury_piledriver','fury_fireman','fury_throw')):return 'suplex'
    if 'attack_shotgun_execute_grab_start' in n:return 'generic'
    if 'mmax' in n and 'parry_disarm_bat' in n:return 'disarm'
    if 'windmill' in n:return '' # ambiguous transitions excluded
    return ''

class Engine:
    GAP=.32
    def __init__(self,log):
        self.log=log;self.paths={};self.by_control={};self.effects=[];self.last={};self.fury=False;self.seq=None;self.melee=None;self.heartbeat=None;self.bail=None;self.bail_arm=0;self.fire=None;self.retract_until=0;self.b_down=None;self.repair_start=None;self.camera_inside=False;self.vehicle=None;self.vehicle_at=-1e9;self.seat_at=-1e9;self.onfoot_at=-1e9;self.board_at=-1e9;self.hit_at=-1e9;self.aim_at=-1e9;self.shield=None;self.jump=None;self.last_landing=-1e9;self.native_until=0;self.last_gain=-1e9;self.equip_pending=0;self.equip_last=-1e9;self.weapon_mode='unknown';self.weapon_explicit=False;self.disarm=None;self.native_active=False;self.interaction=None;self.repair_instance=None;self.reload_at=-1e9;self.last_fire=-1e9;self.retract_used=True;self.b_edge=-1e9;self.jump_input=-1e9;self.side_seen=-1e9;self.side_target=None;self.selected_target=None;self.side_hold=False;self.flash_at=-1e9;self.repair_last_exit=-1e9;self.speed=None;self.speed_at=-1e9;self.fuel=None;self.fuel_at=-1e9;self.side_pressed=None;self.side_selection_at=-1e9;self.side_selection_source=None;self.last_counter=-1e9;self.repair_moving=False;self.creature=None;self.combat_at=-1e9;self.fuel_samples=[];self.fuel_vehicle=None;self.fuel_rate=0.;self.fuel_fast_at=-1e9;self.gui_weapon_at=-1e9;self.side_blocked=True;self.lt_down=False;self.a_down=False;self.jump_trial=None;self.jump_misses=0;self.routine_at=-1e9;self.nav_at=-1e9;self.unknown_jump=None;self.long_move=None;self.flame_on=None;self.side_latched=False;self.side_closed=False;self.last_jump_press=-1e9;self.last_fp={};self.request_at=-1e9;self.request_target=None;self.request_open=False;self.request_start=-1e9;self.request_release=-1e9;self.retract_release=False;self.retract_context_at=-1e9;self.landing_instance=None;self.last_landing_key=None;self.clock_limb=None;self.request_descriptor=None;self.request_thread=None;self.pending_flame=None;self.flame_members=set();self.side_start=None;self.retract_state_pair=None;self.retract_candidate_at=None;self.finisher_claim=None;self.weapon_chain=0;self.weapon_chain_at=-1e9;self.weapon_chain_count=None
    def say(self,msg,**extra):self.log(msg,**extra)
    def debounce(self,k,t,gap):
        if t-self.last.get(k,-1e9)<gap:return False
        self.last[k]=t;return True
    def td(self,levels):return tuple(cl(v*(1.3 if self.fury else 1),50 if i<2 else 100) for i,v in enumerate(levels))
    def pulse(self,t,name,levels,hold=.06,decay=.25,priority=80,delay=0):
        def f(age):return tuple(cl(v*(1 if age<hold else max(0,1-(age-hold)/max(decay,.001))**1.15)) for v in levels)
        self.effect(t,name,hold+decay,f,priority,delay)
    def effect(self,t,name,duration,fn,priority,delay=0):
        self.effects.append((t+delay,duration,fn,priority,name));self.say(name,delay_s=delay,duration_s=duration)
    def inside(self,t):
        if self.vehicle is not None and t-self.vehicle_at<1.0:return self.vehicle
        if t-self.onfoot_at<.6 and self.onfoot_at>self.seat_at:return False
        return self.camera_inside or t-self.seat_at<.6
    def live(self,k):return any(v['kind']==k for v in self.paths.values())
    def anim(self,row,t):
        paths=row.get('clip_paths') or []
        if isinstance(paths,str):paths=[paths]
        control=str(row.get('control','?'));clock=row.get('clock_s');dur=row.get('duration_s');weight=row.get('weight',1)
        if not isinstance(clock,(int,float)) or not isinstance(dur,(int,float)) or not math.isfinite(clock) or not math.isfinite(dur):return
        if not isinstance(weight,(int,float)) or weight<.025:return
        names={str(p).lower().replace('\\','/') for p in paths};current=set()
        if any(routine_path(p) for p in names):self.routine_at=t
        fp=str(row.get('clip_fingerprint') or '')
        if not names and fp in JUMP_FP:
            self.fingerprint_jump(fp,control,clock,dur,t)
            return
        if any('jump_land_light_to_run' in p or 'fall_land_light_to_run' in p for p in names):
            self.landing_cue(t,'landing-to-run clip')
        for p in sorted(names):
            n=p.rsplit('/',1)[-1]
            if '/mmax/vehicle/' in p and 'seat_' in n and 'into' not in n:self.seat_at=t
            if '/mmax/' in p and '/vehicle/' not in p and any(x in n for x in ('_tr_jump_','_gn_jog','_gn_run','_gn_walk','_gn_navigation','_tr_fall_')):self.onfoot_at=t
            k=kind(p)
            if not k:continue
            key=control+'|'+p;current.add(key);old=self.paths.get(key)
            if old and clock+.14<old['clock'] and t-old['last']<self.GAP:
                self.paths.pop(key,None);self.end(key,old,t);old=None
            if not old:
                self.paths[key]={'kind':k,'path':p,'last':t,'clock':clock,'dur':dur,'start':t,'complete':False}
                self.start(key,k,p,t,clock,dur)
            else:old.update(last=t,clock=clock,dur=dur)
            item=self.paths[key]
            if k=='aim':self.aim_at=t
            if self.long_move and self.long_move['key']==key:
                self.long_move.update(clock=clock,last_seen=t)
            q=self.seq
            if q and q['key']==key:
                q['clock']=clock;q['last_seen']=t
                if q.get('disarm_stages'):
                    for cue in list(q['disarm_stages']):
                        if clock>=cue:
                            q['disarm_stages'].remove(cue)
                            if clock-cue<=.25:self.effect(t,'Shiv disarm intermediate cue',.12,lambda a:self.td((20,0,0,0) if a<.06 else (0,20,0,0)),93)
                if q.get('slice_clock') is not None and not q.get('slice_done') and clock>=q['slice_clock']:
                    q['slice_done']=True;self.effect(t,'Additional shiv sweep',.14,lambda a:self.td((50,0,0,0) if a<.065 else (0,50,0,0)),93);self.pulse(t,'Additional dual-trigger close pulse',(50,50,0,0),.065,.18,93,delay=.14)
            if self.clock_limb and self.clock_limb['key']==key:
                a=self.clock_limb
                for cue in list(a['pending']):
                    if clock>=cue-.025:
                        a['pending'].remove(cue)
                        if clock-cue<.35:
                            self.pulse(t,'Authored limb impact',self.td((0,0,100,100)),.085,.43,100)
                            self.effect(t,'Authored limb trigger double pulse',.13,lambda age:self.td((30,30,0,0) if age<.04 else (10,10,0,0) if .07<=age<.115 else ZERO),100)
                            self.last['clock_limb_impact']=t
                if not a['pending']:self.clock_limb=None
            if k=='repair_enter' and clock>=dur-.08 and self.repair_instance and self.repair_instance.get('key')==key:
                self.repair_ready(t,'entry clock complete')
            if k in ('jump','jump_shared') and clock>=dur-.035 and dur>.12 and not item['complete']:
                item['complete']=True;self.jump_end(t,key,'clip clock end')
        oldkeys=self.by_control.get(control,set())
        for key in oldkeys-current:
            v=self.paths.pop(key,None)
            if v:self.end(key,v,t)
        self.by_control[control]=current
        if len(self.by_control)>4096:self.by_control={k:v for k,v in self.by_control.items() if v}
    def interaction_values(self,fam,age):
        if fam=='water_low':
            # 1 percentage point per half second, triangular alternating sweep.
            x=(age/0.5)%8;v=cl(x if x<=4 else 8-x,4)
            return (cl(v*.5),cl((4-v)*.5),0,0)
        if fam=='water_tap':
            i=int(age/.13);u=((i*1103515245+12345)&0x7fffffff)/2147483648
            return (0,cl(2*min(1,age/9)),cl(4*u if age%.13<.065 else 0,4),0)
        if fam=='drink':
            # One 750ms gulp and 250ms of silence per second.
            q=age%1.0;v=max(0,min(1,q/.22,(.75-q)/.53))
            return (cl(3*v),cl(3*v),0,0)
        if fam=='fuel':
            # Staggered opening texture, then steady trigger baseline.
            base=3 if age>=.80 else 1 if age<.12 else 0 if age<.22 else 1 if age<.32 else 0 if age<.42 else 2 if age<.60 else 0 if age<.68 else 3
            # Two opening glugs at 0 and 0.5s; steady glugs at 1.5, 2.5, ...
            # Keep one identical shape at both cadences, with a 0.5s slot maximum.
            q=age if age<.5 else age-.5 if age<1.5 else (age-1.5)%1.0
            left=cl(3*q/.145) if q<.145 else 0
            right=cl(3*(1-(q-.145)/.215)) if .145<=q<.36 else 0
            return (base,base,left,right)
        if fam=='zipline':
            strong=getattr(self,'cfg',{}).get('strong_zipline')=='on'
            v=cl(10+40*min(1,age/7) if strong else 5+25*min(1,age/12))
            return (v,v,0,0)
        return ZERO
    def stop_interaction(self,t,reason):
        a=self.interaction
        if a and a['stage']!='decay':
            if a['stage']=='loop' and (not a.get('combat_fallback') or t>=a['loop']):
                a['last_levels']=self.interaction_values(a['fam'],max(0,t-a['loop']));a['stage']='decay';a['end']=t
            else:self.interaction=None
            self.say('Interaction stop '+a['fam'],reason=reason)
    def interaction_phase(self,fam,phase,t,dur,combat=False,clock=0):
        a=self.interaction
        if phase=='start':
            if a and a['fam']==fam and a['stage'] in ('armed','loop'):return
            if a:self.stop_interaction(t,'new interaction')
            self.interaction={'fam':fam,'stage':'armed','start':t,'deadline':t+max(5,min(15,dur+4)),'loop':None,'last_seen':t}
            if fam=='zipline':self.interaction.update(stage='loop',loop=t+.35,deadline=t+60,last_seen=t+.35)
            if fam=='fuel':self.interaction.update(stage='loop',loop=t+max(.12,dur*.65),deadline=t+60,last_seen=t+max(.12,dur*.65))
            if fam=='drink' and combat:
                # Combat start is a known variant; missing loop must not prevent feedback.
                # Start at the observed end of the entry clip, bounded to 1.5s if no loop appears.
                onset=t+max(0,min(2.0,dur-clock))
                self.interaction.update(stage='loop',loop=onset,deadline=onset+1.5,last_seen=onset,combat_fallback=True)
                self.say('Combat drink · bounded start-only fallback',onset_delay=onset-t)
            self.say('Interaction armed '+fam)
        elif phase=='loop' and a and a['fam']==fam and (a['stage']=='armed' or a.get('combat_fallback')):
            if a['stage']=='armed' or t<a['loop']:a['loop']=t
            a.update(stage='loop',deadline=t+60,last_seen=t,combat_fallback=False);self.say('Interaction loop '+fam)
        elif phase=='end' and a and a['fam']==fam:self.stop_interaction(t,'end animation')
    def repair_ready(self,t,reason):
        q=self.repair_instance
        if q and not q['ready']:
            q['ready']=True;q['start']=t;q['last']=t;self.say('Repair entry completed',reason=reason)
    def start(self,key,k,p,t,clock,dur):
        self.say('Animation start '+k,path=p,clock=clock,duration=dur)
        remain=max(.12,min(8,dur-clock))
        if k in ('exit','abandon','jump','jump_shared','land_roll','shiv','shiv_other','shiv_reversal','neck','limb','generic','wall_start','superman','suplex','melee','disarm','grab_into','shield','shot'):self.reset_weapon_chain()
        if k.startswith('interaction:'):
            self.reset_weapon_chain()
            _,fam,phase=k.split(':');self.interaction_phase(fam,phase,t,dur,combat='heal_combat' in p,clock=clock);return
        if k=='repair_enter':
            if self.repair_instance is None and t-self.repair_last_exit>.15 and self.debounce('repair_enter',t,.8):
                self.repair_instance={'allowed':self.inside(t),'start':t,'last':t,'loop_seen':False,'ready':False,'key':key};self.say('Repair transition opened · occupancy checked at entry',speed=self.speed if t-self.speed_at<1 else None)
            return
        if k=='repair_exit':
            self.repair_instance=None;self.repair_start=None;self.repair_last_exit=t;self.say('Repair exit transition');return
        if k=='repair':
            if self.repair_instance is None and self.inside(t) and not self.live('repair_exit'):
                self.repair_instance={'allowed':True,'start':t,'last':t,'loop_seen':True,'ready':True,'key':key};self.say('Repair loop independently armed')
            if self.repair_instance:
                self.repair_instance['allowed']=bool(self.repair_instance['allowed'] and self.inside(t))
                self.repair_ready(t,'first repair loop confirms arrival');self.repair_instance['loop_seen']=True;self.repair_instance['last']=t
            return
        if k=='flashlight':
            self.flash(t,'animation fallback');return
        if k in ('low_object_stomp','creature_watch'):
            if 'special_critical_floored_stomp' in p and self.debounce('creature_watch',t,.5):
                self.creature={'start':t,'key':key,'until':t+min(1.7,remain+.2),'shake':None,'combat':False};self.say('Creature stomp candidate armed',path=p,clock=clock,duration=dur)
            return
        if k=='neck_end':
            if self.seq and self.seq['kind']=='neck':
                self.seq.update(key=key,end=None,deadline=t+remain+1.0,buildup_end=t+min(remain,.7));self.say('Neck sequence continued into end phase')
            return
        if k=='clothesline':
            if self.debounce('clothesline',t,.8):
                self.pulse(t,'Clothesline · authored timing',(100,100,100,100),.07,.5,100,max(0,.517-clock))
            return
        if k=='grab_into':
            if self.debounce('grab_into',t,.8):
                self.effect(t,'Experimental grab INTO',.19,lambda a:(0,0,0,10 if a<.115 else 30),93,max(0,.5-clock))
            return
        if k=='wall_end':
            if self.seq and self.seq['kind']=='wall_start':self.seq['end']=t;self.seq['deadline']=min(self.seq['deadline'],t+2)
            return
        if k=='equip_into'  and self.debounce('equip',t,.6):self.equip_pending=t+.5;self.equip_last=t
        elif k=='equip' and t-self.equip_last>.9 and self.debounce('equip',t,.6):self.equip_last=t;self.pulse(t,'Harpoon equip', (0,0,0,72),.085,.08,82)
        elif k=='fire' and self.debounce('fire',t,1.10):
            if self.weapon_mode in ('thunderstick','sideburner','other'):self.say('Fire ignored · other weapon selected')
            else:
                self.fire={'start':t,'until':t+1.25};self.retract_until=t+30;self.last_fire=t;self.reload_at=-1e9;self.retract_used=False;self.retract_release=False;self.retract_candidate_at=None;self.retract_state_pair=None;self.say('Harpoon fire · 1.10s strong + up to 0.15s tail',weapon_mode=self.weapon_mode)
        elif k=='reelin':self.retract(t,'named reelin animation')
        elif k=='reload':
            if self.retract_candidate_at is not None and 'lever_to_reload' in p:
                self.say('Harpoon state candidate confirmed by reload',lead_ms=round((t-self.retract_candidate_at)*1000));self.retract_candidate_at=None
            if self.reload_at<self.last_fire and not self.retract_used and t<self.retract_until:
                self.reload_at=t;self.retract_until=min(self.retract_until,t+1.5);self.say('Harpoon reload · awaiting reelin cue; no button proxy')
        elif k=='exit':self.request_open=False;self.request_target=None;self.retract_release=False;self.pending_flame=None;self.camera_inside=False;self.vehicle=None;self.onfoot_at=t;self.seat_at=-1e9;self.retract_until=0;self.bail_arm=0;self.side_hold=False;self.side_pressed=None;self.fuel_fast_at=-1e9;self.fuel_samples=[];self.fuel=None;self.repair_instance=None;self.repair_start=None;self.jump=None;self.jump_trial=None;self.unknown_jump=None;self.side_latched=False;self.flame_on=None
        elif k=='abandon':self.request_open=False;self.request_target=None;self.retract_release=False;self.pending_flame=None;self.bail_arm=t+5;self.camera_inside=False;self.vehicle=None;self.seat_at=-1e9;self.retract_until=0;self.repair_instance=None;self.repair_start=None;self.side_hold=False;self.side_pressed=None;self.fuel_fast_at=-1e9;self.fuel_samples=[];self.fuel=None
        elif k=='fetal' and t<=self.bail_arm and self.debounce('bail',t,3):self.bail={'start':t,'getup':None,'until':t+5,'heartbeat_at':t+5,'heartbeat_done':False};self.say('Bailout · main motors only')
        elif k=='getup' and self.bail and self.bail['getup'] is None:self.bail['getup']=t;self.bail['until']=min(self.bail['until'],t+1);self.bail['heartbeat_at']=self.bail['until'];self.say('Bailout recovery decay')
        elif k=='seat_hit':
            self.hit_at=t
            if t-self.board_at<=.45:self.seated(t,'boarding action + seat clip')
        elif k.startswith('land_'):
            # Deduplicate multiple controls reporting the same landing; a new clip clock can start another landing.
            prev=self.landing_instance
            if prev and t-prev['time']<.22 and (prev['path']==p or clock>.12):return
            self.landing_instance={'time':t,'path':p,'key':key}
            self.last_landing=t
            if k=='land_roll':
                self.jump=None;self.jump_trial=None;self.unknown_jump=None
                if self.debounce('land_roll',t,.75):self.effect(t,'Rolling landing',.36,lambda a:(0,0,cl((26 if a%.09<.05 else 9)*(1-a/.36)),cl(12*(1-a/.36))),74)
                return
            if k in ('land_light','land_medium'):
                self.jump=None
                self.jump_pulse(t,'Non-damaging landing '+k,confirmed=True)
                return
            self.jump=None;self.jump_trial=None;self.unknown_jump=None
            s=k[5:]
            if self.debounce(k,t,.8):self.heartbeat={'start':t,'next':t,'pulse':t,'amp':{'heavy':42,'critical':60}[s]};self.say('Landing heartbeat '+s)
        elif k in ('jump','jump_shared'):
            fresh=t-self.jump_input<.65;inside=self.inside(t)
            reason='shared input missing' if k=='jump_shared' and not fresh else 'vehicle gate' if inside else 'duplicate' if self.jump is not None else 'armed'
            self.say('Jump candidate decision',reason=reason,path=p,clock=clock,duration=dur,input_age=t-self.jump_input,inside=inside,key=key)
            if reason=='armed':
                self.jump={'key':key,'start':t,'deadline':t+min(3.5,remain+1.0),'due':None}
                self.jump_trial=None;self.unknown_jump=None;self.jump_misses=0
        elif k=='aim':self.aim_at=t
        elif k=='shot' and self.debounce('shot',t,1.34):
            aimed=t-self.aim_at<.45 or self.live('aim');delay=.5 if aimed else .15
            self.pulse(t,'Shotgun shot'+(' · aimed +0.5s' if aimed else ' · quick +150ms'),(100,100,100,100),.06,1,96,delay)
        elif k=='shield' and self.debounce('shield',t,.7):
            self.shield={'start':t,'deadline':t+remain+.6,'hits':0};self.say('Shield shatter gate armed');self.pulse(t,'Shield opening kick',(75,75,100,100),.065,.13,100)
        elif k=='melee' and self.debounce('melee',t,.65):
            self.melee={'key':key,'start':t,'deadline':t+remain+2,'end':None,'hits':0};self.seq=None;self.disarm=None;self.say('Melee execution · up to two gains during clip or 2s after',path=p);self.pulse(t,'Melee opening kick candidate',self.td((0,0,76,76)),.055,.12,99)
        elif k=='disarm' and self.debounce('disarm',t,.8):
            self.seq=None;self.disarm={'key':key,'start':t,'earliest':t+max(.25,.90-clock),'deadline':t+max(.35,1.40-clock),'clock':clock};self.say('Disarm window armed · combat ID 36 / native edge / timed fallback',path=p)
        elif k=='suplex':
            # Dedicated owner; no shared Fury-event or preceding sequence dependency.
            if self.long_move and self.long_move['key']==key:return
            if self.long_move and t-self.long_move['start']<.35:return
            self.seq=None;self.melee=None;self.disarm=None
            cue=1.13333 if 'piledriver' in p else .93333 if 'fireman' in p else 1.0
            self.long_move={'key':key,'start':t,'clock':clock,'last_seen':t,'cue':cue,'due':t+max(0,cue-clock),'deadline':t+remain+.6,'ramp':min(1.4,max(.3,remain*.55)),'end':None}
            self.say('Independent long-move sequence armed',path=p,cue=cue,clock=clock)
        elif k in ('neck','limb') and p.rsplit('/',1)[-1] in LIMB_CUES:
            if self.clock_limb and (self.clock_limb['key']==key or t-self.clock_limb['start']<.35):return
            if clock>.35 and not any(abs(clock-c)<.15 for c in LIMB_CUES[p.rsplit('/',1)[-1]]):return
            self.seq=None;self.clock_limb={'key':key,'start':t,'pending':[x for x in LIMB_CUES[p.rsplit('/',1)[-1]] if x>=clock-.10],'deadline':t+max(5,remain*3)};self.say('Independent authored limb sequence',path=p,cues=self.clock_limb['pending'])
        elif k in ('shiv','shiv_other','shiv_reversal','neck','limb','generic','wall_start','superman') and not self.long_move and not self.clock_limb and not self.melee and not self.disarm and (not self.seq or (self.seq['kind']=='generic' and k!='generic') or (self.seq['end'] is not None and self.seq['key']!=key and (self.seq['kind'] not in ('suplex','neck') or self.seq['hits']>0 or (k in ('suplex','limb') and t-self.seq['end']>.20)))) and ((self.seq and self.seq['kind']=='generic' and k!='generic') or self.debounce('takedown',t,.45)):
            if self.seq and self.seq['kind']=='generic' and k!='generic':self.say('Specific takedown superseded generic window',path=p)
            self.seq={'key':key,'kind':k,'start':t,'deadline':t+remain+2.4,'end':None,'hits':0,'ramp':min(1.4,max(.3,remain*.55)),'buildup_end':t+min(4,max(.65,remain+.5))}
            if k=='superman':self.seq['deadline']=t+min(1.35,remain+.10)
            if k=='suplex':
                cue=1.13333 if 'piledriver' in p else .93333 if 'fireman' in p else 1.0
                self.seq.update(fallback_clock=cue,fallback_due=t+max(.05,cue-clock)+.25,clock=clock,last_seen=t,fallback_used=False)
            if k=='limb':
                self.seq['deadline']=t+min(3.5,remain+.5)
                self.seq['buildup_end']=t+min(2.5,remain+.25)
            self.say('Takedown window armed · '+k,path=p,hard_deadline_s=self.seq['deadline']-t)
            if k=='shiv':
                def sweep(a):return self.td((50,0,0,0) if a<.065 else (0,50,0,0) if a<.14 else ZERO)
                self.effect(t,'Shiv trigger sweep · earlier',.14,sweep,93,max(0,.20-clock))
                self.effect(t,'Knife draw texture',.10,lambda a:(0,0,0,cl(20*(1-a/.10))),93,0)
                if 'kneeling_behind_kill' in p:self.seq.update(slice_clock=.40,slice_done=False)
            elif k=='shiv_reversal':
                self.pulse(t,'Shiv reversal opening pulse',self.td((0,0,35,35)),.035,.075,94)
                if 'combat_counter_disarm_shiv' in p:self.seq['disarm_stages']=[x for x in ((.70,2.0) if '_l.' in p else (.70,1.86667)) if x>=clock-.20]
            elif k=='generic' :self.pulse(t,'Experimental opening jolt',self.td((0,0,78,78)),.065,.08,94)
        elif k=='dropkick' and self.debounce(k,t,.4):self.pulse(t,'Fury dropkick',self.td((0,0,75,75)),.065,.5,94)
        elif k=='elbow':self.native_until=t+1.8
    def jump_pulse(self,t,reason,confirmed=False):
        landing=self.landing_instance or {}
        max_land=(confirmed and reason.startswith('Non-damaging landing ') and
                  landing.get('time')==t and '/mmax/' in landing.get('path',''))
        if not max_land and self.inside(t):return False
        # A recognized landing and a speculative fallback must not double-fire.
        if not self.debounce('jump_tap',t,.20 if confirmed else .38):return False
        self.jump_trial=None;self.unknown_jump=None
        self.pulse(t,reason,(0,0,8,8),.045,.09,70)
        return True
    def landing_cue(self,t,reason):
        if self.jump:self.jump_end(t,self.jump['key'],reason)
        elif self.jump_trial or self.unknown_jump:self.jump_pulse(t,'Landing confirmation · '+reason)
    def fingerprint_jump(self,fp,control,clock,dur,t):
        ident=(fp,control);old=self.last_fp.get(ident);self.last_fp[ident]=(t,clock)
        if len(self.last_fp)>128:self.last_fp={k:v for k,v in self.last_fp.items() if t-v[0]<3}
        if not self.jump_trial or self.jump or self.inside(t) or abs(dur-JUMP_FP[fp])>.035:return
        trial=self.jump_trial;age=t-trial['start']
        if not 0<=age<=1.65:return
        q=self.unknown_jump
        if not q:
            # Require a new early sample, not a clip already active before input.
            if age>.80 or clock>.22 or (old and old[0]<trial['start'] and t-old[0]<.35 and clock>=old[1]-.04):return
            self.unknown_jump={'fp':fp,'control':control,'first':t,'clock':clock,'last':t,'initial':clock,'duration':dur,'count':1}
            self.say('Experimental jump fingerprint armed',fingerprint=fp,clock=clock,duration=dur,input_age=age)
        elif q['fp']==fp and q['control']==control:
            if clock+.12<q['clock']:self.unknown_jump=None;return
            q['clock']=clock;q['last']=t;q['count']+=1
            if q['count']>=2 and clock-q['initial']>=.10 and clock>=dur-.075:
                self.jump_misses=0;self.jump_pulse(t,'Experimental fingerprint landing')
    def jump_fallback_tick(self,t):
        a=self.jump_trial
        if not a:return
        if self.inside(t) or self.jump or self.interaction or t-self.combat_at<.18:
            self.jump_trial=None;self.unknown_jump=None;return
        age=t-a['start']
        # Observed routine dropout is only a grounded-state proxy, not a true physics read.
        if a['baseline'] and age>=.16 and t-self.routine_at>.16 and t-self.nav_at>.16:a['gap']=True
        if age>=.85 and not a['counted']:
            a['counted']=True;self.jump_misses=min(2,self.jump_misses+1)
            self.say('Jump recognition miss',count=self.jump_misses,routine_dropout=a['gap'],baseline=a['baseline'],fingerprint=bool(self.unknown_jump))
        q=self.unknown_jump
        if q and q['count']>=2 and q['clock']-q['initial']>=.10 and q['clock']>=q['duration']-.18 and t-q['last']>.14:
            self.jump_misses=0;self.jump_pulse(t,'Experimental fingerprint near-end landing');return
        if age>=.95 and a.get('game_request') and not q:
            self.jump_pulse(t,'Experimental game-side jump request fallback');return
        if age>=.9 and a['gap'] and not q:
            self.jump_pulse(t,'Experimental LT fallback · routine dropout');return
        if age>1.8:self.jump_trial=None;self.unknown_jump=None;self.say('Jump input window closed without confident landing')
    def jump_end(self,t,key,reason):
        if self.jump and self.jump['key']==key and self.jump['due'] is None:
            self.jump['due']=t;self.jump['deadline']=t+.22;self.say('Jump end · immediate tap',reason=reason)
    def end(self,key,v,t):
        k=v['kind']
        if self.clock_limb and self.clock_limb['key']==key:self.clock_limb=None
        if k=='repair_enter' and self.repair_instance and self.repair_instance.get('key')==key and v['clock']>=v['dur']-.25:self.repair_ready(t,'entry ended near completion')
        if k in ('jump','jump_shared','land_light','land_medium'):self.say('Jump/landing clip end',path=v['path'],clock=v['clock'],duration=v['dur'],key=key,complete=v['complete'])
        if k in ('jump','jump_shared') and not v['complete']:
            if v['clock']>=max(.08,v['dur']-.30):self.jump_end(t,key,'clip ended near completion')
            elif self.jump and self.jump['key']==key and self.jump['due'] is None:
                # Explicit replacement at a substantially earlier clock is an interruption.
                if v['clock']>=.50 and not self.inside(t):self.jump_end(t,key,'observed clip loss (experimental)')
                else:self.jump=None;self.say('Jump interrupted; tap cancelled')
        if self.long_move and key==self.long_move['key']:
            self.long_move['end']=t
            if v['clock']<self.long_move['cue']-.32 and t<self.long_move['due']-.12:
                self.long_move=None;self.say('Independent long move cancelled · early clip interruption')
        if self.melee and key==self.melee['key'] and self.melee['end'] is None:self.melee['end']=t;self.melee['deadline']=min(self.melee['deadline'],t+2);self.say('Melee end · remaining Fury window 2s')
        if self.seq and key==self.seq['key'] and self.seq['end'] is None and self.seq['kind']!='wall_start':
            self.seq['end']=t;self.seq['deadline']=min(self.seq['deadline'],t+(.12 if self.seq['kind']=='superman' else 2));self.say('Takedown end · bounded impact window')
        if k=='shield' and self.shield and not self.live('shield'):self.shield['deadline']=min(self.shield['deadline'],t+.18)
    # because fleshlights deserve some love too
    # I mean flashing lights
    # She don't believe in shooting stars , but she believes in shoes and cars
    def flash(self,t,reason):
        if t-self.flash_at>.45:
            self.flash_at=t;self.effect(t,'Flashlight click · '+reason,.30,lambda a:(0,0,3,0) if a<.15 else (0,0,0,3),45)
    def retract(self,t,reason):
        if not self.retract_used and t<self.retract_until and self.weapon_mode not in ('thunderstick','sideburner','other') and self.inside(t):
            self.retract_used=True;self.retract_until=0;self.pulse(t,'Harpoon retract · '+reason,(0,0,82,82),.065,.24,90)
    def harpoon_state(self,d,t):
        # Descriptors contain session-specific object references. Match the stable
        # observed descriptor class and retain the pair for this shot, not raw VM slots.
        if self.weapon_mode!='harpoon' or not self.inside(t) or self.retract_used or not self.last_fire<t<self.retract_until or self.flame_on or self.pending_flame:return
        args=d.get('args') or [];res=d.get('result') or {}
        if len(args)<2 or res.get('tag')!=0x10000 or res.get('value') not in (0,1):return
        desc=[]
        for obj in args[:2]:
            if not isinstance(obj,dict) or obj.get('tag')!=0x70000:return
            pair=obj.get('descriptor')
            if not isinstance(pair,list) or len(pair)!=2 or pair[0] in ('0','0x0',None):return
            if obj.get('descriptor_rva')!='0x17acbf0' and pair[1]!='0x1417acbf0':return
            desc.append(tuple(pair))
        pair=tuple(desc)
        if self.retract_state_pair is not None and pair!=self.retract_state_pair:
            self.say('Harpoon state other descriptor · shadow',descriptor=pair,value=res['value']);return
        if res['value']==1:
            self.retract_state_pair=pair;return
        if t-self.last_fire<.35:return
        self.retract_state_pair=pair;self.retract_candidate_at=t
        self.retract(t,'state_active zero · experimental')
    def close_sequence(self,t,reason):
        a=self.seq
        if not a:return
        k=a['kind'];a['hits']+=1
        if k!='generic':self.finisher_claim=(t+.38,k)
        if k=='shiv':self.pulse(t,'Approved shiv closing '+reason,self.td((38,38,86,86)),.09,.50,100)
        elif k in ('shiv_other','shiv_reversal'):
            levels=self.td((38,38,100,100))
            self.effect(t,'Shiv impact '+reason,.105,lambda age:tuple(cl(v*(1 if age<.028 else .5 if age<.045 else 1 if age<.075 else max(0,1-(age-.075)/.03))) for v in levels),100)
        elif k in ('neck','limb'):
            levels=self.td((0,0,100,100))
            self.pulse(t,'Necksnap/limb closing '+reason,levels,.085,.43,100)
            self.effect(t,'Closing trigger double pulse',.13,lambda age:self.td((30,30,0,0) if age<.04 else (10,10,0,0) if .07<=age<.115 else ZERO),100)
        elif k=='suplex':self.pulse(t,'Suplex/Piledriver closing '+reason,self.td((50,50,100,100)),.13,.73,100)
        elif k=='superman':self.pulse(t,'Superman closing '+reason,(100,100,100,100),.07,.5,100)
        elif k=='wall_start':self.pulse(t,'Wallcombo closing '+reason,self.td((38,38,100,100)),.085,.47,100)
        else:self.pulse(t,'Takedown Fury impact '+str(a['hits']),self.td((38,38,86,86)),.09,.50,100)
        if k not in ('generic','suplex') or a['hits']>=2:self.seq=None
        elif k=='suplex' and 'fallback_clock' in a:a['fallback_used']=True
    def seated(self,t,evidence):
        if self.debounce('board_hit',t,.35):self.pulse(t,'Seated reaction · '+evidence,(70,70,85,85),.13,.10,90)
    def reset_weapon_chain(self):
        self.weapon_chain=0;self.weapon_chain_at=-1e9;self.weapon_chain_count=None
        self.effects=[e for e in self.effects if e[4]!='Experimental consecutive weapon feedback']
    def weapon_chain_hit(self,i,t,hit_count=None):
        # Diagnostic test has no ordinary weapon-hit texture: use separate test-only main-motor baselines.
        # Do not compete with an authored sequence or a vehicle effect.
        if self.inside(t) or self.seq or self.melee or self.disarm or self.long_move or self.clock_limb or (self.finisher_claim and t<=self.finisher_claim[0]):
            self.reset_weapon_chain();return
        if t-self.weapon_chain_at<.035 and (hit_count is None or hit_count==self.weapon_chain_count):return
        if t-self.weapon_chain_at>=1 or (isinstance(hit_count,int) and isinstance(self.weapon_chain_count,int) and hit_count<=self.weapon_chain_count):self.reset_weapon_chain()
        self.weapon_chain=min(5,self.weapon_chain+1);self.weapon_chain_at=t;self.weapon_chain_count=hit_count
        gain=1+.1*(self.weapon_chain-1)
        left,right,hold,decay=(30,40,.045,.14) if i==17 else (45,55,.065,.21)
        levels=(0,0,cl(left*gain),cl(right*gain))
        self.pulse(t,'Experimental consecutive weapon feedback',levels,hold,decay,60)
        self.say('Weapon chain step',id=i,step=self.weapon_chain,multiplier=round(gain,2),levels=levels)
    def event(self,row,t):
        typ=row.get('type');n=str(row.get('name') or '').lower();d=row.get('details') or {};i=row.get('id')
        if typ=='weapon_signal_candidate' and n=='weapon_fire_request':
            self.weapon_request(n,d,t);return
        if typ=='weapon_signal_candidate' and n=='state_active':
            self.harpoon_state(d,t);return
        if typ=='weapon_signal_candidate' and n=='harpoon_pull_candidate':
            self.say('Harpoon pull request candidate',details=d);self.retract(t,'queued pull candidate');return
        if typ=='weapon_signal_candidate' and n=='harpoon_reelin_candidate':
            self.say('Observed reelin effect candidate',details=d);self.retract(t,'named effect binding');return
        if n in ('act_press_jump','graph.jump_down','graph.jump_over','act_step_into_fall') and typ in ('weapon_signal_candidate','graph_output','game_event'):
            matched=bool(d.get('player_match',row.get('player_match',False)))
            self.say('Game-side jump candidate',name=n,player_match=matched,inside=self.inside(t))
            if n=='act_press_jump' and matched and not self.inside(t) and self.debounce('game_jump_request',t,.25):
                self.jump_input=t
                if not self.jump:
                    if self.jump_trial:self.jump_trial['game_request']=True
                    else:self.jump_trial={'start':t,'baseline':False,'gap':False,'counted':False,'game_request':True};self.unknown_jump=None
                    self.say('Player-matched jump request armed')
        if typ=='weapon_signal_candidate' and n in ('player_vehicle_speed','player_vehicle_fuel'):
            val=d.get('value');
            if isinstance(val,(int,float)) and math.isfinite(val) and val>=0:
                if n.endswith('speed'):self.speed=float(val);self.speed_at=t
                else:
                    vehicle=d.get('vehicle');value=float(val)
                    if vehicle!=self.fuel_vehicle or t-self.fuel_at>.8 or self.fuel is not None and value>self.fuel+.01:self.fuel_samples=[];self.fuel_fast_at=-1e9
                    self.fuel_vehicle=vehicle;self.fuel=value;self.fuel_at=t
                    self.fuel_samples=[(x,y) for x,y in self.fuel_samples if t-x<=.65]+[(t,value)]
                    if len(self.fuel_samples)>=3:
                        x,y=self.fuel_samples[0];dt=t-x;self.fuel_rate=(y-value)/max(.001,dt)
                        if dt>=.20 and self.fuel_rate>=.025 and value<=1.001 and self.b_down and self.side_pressed is not None and t-self.side_pressed>=.20:
                            self.fuel_fast_at=t
                        if self.b_down and self.debounce('fuel_rate_log',t,.35):self.say('Side Burner fuel rate',rate=self.fuel_rate,fuel=value,mode=self.weapon_mode,blocked=self.side_blocked)
            return
        if typ=='weapon_signal_candidate' and n=='sideburner_flame':
            phase=d.get('phase');obj=d.get('target') or {};target=self.stream_identity(obj)
            if phase=='on' and target and self.inside(t):
                if self.flame_on is None and self.pending_flame is None:self.flame_members.clear()
                self.flame_members.add(target)
                self.pending_flame=(t,target)
                if self.request_open and t-self.request_at<.65:
                    self.flame_on=(t,target);self.side_closed=False;self.say('Side Burner flame activation candidate',target=target)
            elif phase=='off' and target:
                if target in self.flame_members:
                    self.pending_flame=None;self.flame_members.clear()
                if self.flame_on and not self.flame_members:
                    self.flame_on=None;self.side_latched=False;self.side_hold=False;self.side_closed=True;self.fuel_fast_at=-1e9;self.say('Side Burner matching flame deactivation')
            return
        if typ=='weapon_signal_candidate' and n=='sideburner_object_event':
            target=(d.get('target') or {}).get('raw');self.side_seen=t
            if target and target==self.selected_target and self.weapon_mode not in ('harpoon','thunderstick'):
                self.side_target=target;self.say('Side Burner raw reference coincidence · not ownership',event_hash=d.get('event_hash'))
            return
        if typ=='weapon_selection_candidate':
            mode=d.get('mode',row.get('mode'))
            evidence=d.get('evidence',row.get('evidence'))
            explicit=evidence=='Game13 WeaponSelected Call1 argument'
            if evidence=='Game13 explicit selection method':
                self.request_open=False;self.request_target=None;self.retract_release=False;self.pending_flame=None
                self.side_blocked=mode!='sideburner';self.side_latched=False;self.flame_on=None;self.fuel_fast_at=-1e9;self.weapon_mode=mode;self.weapon_explicit=True;self.side_selection_at=t;self.side_selection_source=evidence;self.selected_target=None;self.side_pressed=None;self.side_hold=False;self.fire=None;self.retract_until=0;self.say('Explicit weapon selection '+str(mode));return
            if mode=='noarg':
                self.selected_target=(d.get('target') or {}).get('raw');self.say('No-argument weapon selection · identity unknown; diagnostic only',target=self.selected_target,mode=self.weapon_mode);return
            if mode in ('harpoon','thunderstick') and (explicit or not self.weapon_explicit):
                self.side_blocked=True;self.side_latched=False;self.flame_on=None;self.fuel_fast_at=-1e9
                if explicit:self.weapon_explicit=True;self.selected_target=None;self.side_hold=False
                if mode!=self.weapon_mode:
                    self.request_open=False;self.request_target=None;self.request_descriptor=None;self.pending_flame=None;self.retract_release=False
                    self.say('Vehicle weapon mode '+mode,evidence=evidence);self.weapon_mode=mode
                if mode=='thunderstick':self.fire=None;self.retract_until=0
            return
        if n in ('act_navigate','navigate') and typ=='graph_output':
            # Generic graph outputs are not proof of player ownership. Only use matched ones.
            if d.get('player_match'):self.nav_at=t
        if 'jump_land_light_to_run' in n:self.landing_cue(t,n)
        if (self.seq or self.long_move or self.clock_limb or self.melee) and ('prehit' in n or 'impact' in n or 'camera.shake' in n or 'hit_counter' in n):self.say('Takedown intermediate cue observation',name=n,sequence=(self.seq or self.long_move or self.clock_limb or self.melee).get('key'))
        if n=='ply.on.damage':self.jump_trial=None;self.unknown_jump=None
        if typ=='player_vehicle_candidate':
            self.vehicle=d.get('inside');self.vehicle_at=t
            if self.vehicle and self.jump:self.jump=None;self.say('Jump timer cancelled · vehicle entered')
            self.say('Player GetVehicle candidate',inside=self.vehicle);return
        if typ=='boarding_action' or n=='act_hit_by_spear' and typ in ('graph_output','game_event'):
            self.board_at=t
            # player wrapper match or previously captured action/seat proximity
            if d.get('player_match') or t-self.hit_at<=.45:self.seated(t,'player boarding action' if d.get('player_match') else 'boarding action + recent seat clip')
        if n=='ply.on.damage':self.reset_weapon_chain()
        if self.interaction and n=='ply.on.damage':self.stop_interaction(t,'player damage candidate')
        if self.jump and (n=='ply.on.damage' or typ=='vehicle_telemetry' or typ=='player_vehicle_candidate' and d.get('inside')):self.jump=None;self.say('Jump timer cancelled · damage/vehicle')
        if typ=='combat_move':
            try:i=int(i)
            except (TypeError,ValueError):return
            self.combat_at=t;self.jump_trial=None;self.unknown_jump=None
            if i in (17,18):self.weapon_chain_hit(i,t,row.get('hit_count'))
            elif i not in (19,20,29,30) and not getattr(self,'weapon_inactivity_only',False):self.reset_weapon_chain()
            if self.creature:self.creature['combat']=True
            if i in (29,30):self.fury=i==29
            if i==36 and self.disarm and t<=self.disarm['deadline']+.12:self.close_disarm(t,'combat ID 36')
            if self.seq and t<=self.seq['deadline'] and t-self.seq['start']>=.09 and ((self.seq['kind'] in ('shiv','shiv_other','shiv_reversal') and i==31) or (self.seq['kind']=='neck' and i==16) or (self.seq['kind']=='limb' and i==22)):
                self.close_sequence(t,'combat event '+str(i))
            owner=self.seq and self.seq['kind']!='generic' and t<=self.seq['deadline']
            recent=self.finisher_claim and t<=self.finisher_claim[0]
            if (owner or recent or self.melee or self.disarm) and i in (15,16,24,26,31,33):self.say('Independent finisher deferred to animation owner',id=i)
            if not (owner or recent or self.melee or self.disarm) and not self.long_move and not self.clock_limb and t-self.last.get('clock_limb_impact',-1e9)>.38 and t-self.last.get('long_impact',-1e9)>.38 and i in (15,16,24,26,31,33) and self.debounce('finish'+str(i),t,.1):self.pulse(t,'Independent finisher event '+str(i),self.td((0,0,45,48)),.055,.10,65)
        if typ not in ('game_event','direct_gui','graph_output'):return
        if n=='gui_weapon_changed' and self.debounce('gui_weapon_change',t,.16):
            self.request_open=False;self.request_target=None;self.retract_release=False;self.pending_flame=None
            self.gui_weapon_at=t;self.side_blocked=False;self.side_hold=False;self.side_latched=False;self.flame_on=None;self.side_pressed=None;self.fuel_fast_at=-1e9;self.weapon_mode='unknown';self.weapon_explicit=False;self.say('Weapon changed · awaiting specific selection evidence')
        if n=='ply.camera.shake.medium' and self.creature and t<=self.creature['until'] and self.creature['shake'] is None:
            self.creature['shake']=t;self.say('Creature stomp camera anchor',combat=self.creature['combat'])
        if n in ('player.flashlight.toggle','player.flashlight.set.on','player.flashlight.set.off'):self.flash(t,n)
        if re.fullmatch(r'(?:effect\.harpoon\.reelin|charpoon_reelin|harpoon_reelin|harpoon_retract_addon_0[1-7])',n):self.retract(t,'named reelin event candidate')
        if any(x in n for x in ('kill_creature','food_creature','health_full','health.full','eat_creature')) and self.debounce('creature_event',t,.3):self.say('Creature prompt/event candidate · diagnostic only',name=n)
        if n=='ply.fury.enter':self.fury=True
        elif n=='ply.fury.exit':self.fury=False
        if n in ('cam.activate.player.driving','cam.activate.in.vehicle.combat'):self.camera_inside=True
        elif n=='cam.deactivate.player.driving':self.camera_inside=False # camera is not a reliable exit trigger
        if n=='gui_ogc_effects_shatter':
            if self.shield and self.shield['hits']<3 and t<=self.shield['deadline'] and self.debounce('shatter',t,.09):
                self.shield['hits']+=1;h=self.shield['hits'];self.pulse(t,'Shield shatter hit '+str(h),(100,100,100,100),.055,.62 if h==3 else .12,100)
            else:self.say('Shatter ignored · no active gate or duplicate')
        if typ=='game_event' and re.fullmatch(r'fury_gain_[1-4]',n) and t-self.last_gain>.045:
            self.last_gain=t
            if self.creature:self.creature['combat']=True
            if self.melee and t-self.melee['start']>=.09 and t<=self.melee['deadline'] and self.melee['hits']<2:
                self.melee['hits']+=1;self.pulse(t,'Melee Fury impact '+str(self.melee['hits']),self.td((38,38,100,100)),.055,.34,99)
                if self.melee['hits']==2:self.melee=None
            elif self.seq and t<=self.seq['deadline'] and t-self.seq['start']>.09 and self.seq['hits']<2:
                self.close_sequence(t,'Fury gain')
    def button(self,down,t,jump=False,lt=0):
        lt_down=lt>=30 if not self.lt_down else lt>=20
        if lt_down!=self.lt_down:self.say('LT jump input edge',down=lt_down,value=lt,inside=self.inside(t),jump_active=bool(self.jump));self.lt_down=lt_down
        if jump!=self.a_down:self.say('A input edge',down=jump,inside=self.inside(t));self.a_down=jump
        if jump or lt_down:self.jump_input=t
        if lt_down and not getattr(self,'_prev_lt',False) and not self.inside(t):
            self.last_jump_press=t
            if not self.jump and (self.jump_trial is None or self.jump_trial.get('counted')):
                self.jump_trial={'start':t,'baseline':t-max(self.routine_at,self.nav_at)<.38,'gap':False,'counted':False};self.unknown_jump=None
                self.say('Experimental LT trial',routine_baseline=self.jump_trial['baseline'])
        self._prev_lt=lt_down
        if self.b_down is not None and down and not self.b_down:
            self.b_edge=t;self.say('B edge',inside=self.inside(t),weapon_mode=self.weapon_mode,armed=t<self.retract_until,used=self.retract_used)
        if self.b_down and not down:self.say('B release',held=t-self.b_edge)
        self.b_down=down
        # Physical buttons remain diagnostic only for weapons.
    @staticmethod
    def stream_identity(obj):
        desc=obj.get('descriptor')
        if isinstance(desc,list) and len(desc)==2 and all(v not in ('0','0x0',None) for v in desc):return tuple(desc)
        raw=obj.get('raw');return raw if raw and raw!='0x0' else None
    def weapon_request(self,n,d,t):
        phase=d.get('phase');obj=d.get('target') or {};target=obj.get('raw');descriptor=obj.get('descriptor');thread=d.get('thread_id')
        if not target or target=='0x0' or not self.inside(t):return
        # Prefer descriptor continuity; a reused temporary slot is not identity.
        identity=self.stream_identity(obj);previous=self.stream_identity({'raw':self.request_target,'descriptor':self.request_descriptor})
        same=identity is not None and identity==previous and (thread==self.request_thread or thread is None and self.request_thread is None)
        if same and target!=self.request_target and self.debounce('request_descriptor_match',t,.5):self.say('Experimental request continuity across VM slots',target=target,previous=self.request_target,descriptor=descriptor)
        if phase in ('pressed','held'):
            if self.request_target is not None and not same and self.request_open:return
            new=not self.request_open
            self.request_target=target;self.request_descriptor=descriptor;self.request_thread=thread;self.request_at=t;self.request_open=True
            if new:
                # Retain a nearby flame candidate; side_tick independently checks fuel and request.
                self.flame_on=self.pending_flame if self.pending_flame and 0<=t-self.pending_flame[0]<=.65 else self.flame_on
                self.pending_flame=None;self.request_start=t;self.say('Game-side weapon request opened',phase=phase,target=target,mode=self.weapon_mode)
            if self.retract_release and self.weapon_mode=='harpoon' and not self.flame_on and not self.pending_flame and t-self.last_fire>.35 and (new or phase=='pressed'):
                self.say('Previous Harpoon request proxy · shadow only');self.retract_release=False
        elif phase in ('released','notheld') and same:
            if self.request_open:
                self.request_release=t;self.say('Game-side weapon request closed',phase=phase,target=target)
                if not self.retract_used and t<self.retract_until:self.retract_release=True
            self.request_open=False;self.side_hold=False;self.flame_on=None;self.pending_flame=None
    def side_tick(self,t):
        request=self.request_open and t-self.request_at<.65
        fuel_ok=self.fuel is not None and self.fuel>0 and t-self.fuel_at<3.0
        # An old Harpoon/Thunderstick selection can survive a switch to Side Burner.
        # Begin immediately on confirmed flame + request + fresh positive fuel.
        # For an ambiguous selection, allow a short onset grace then require
        # measured fuel consumption to sustain it. Never use the physical B button.
        fuel_burning=False
        if len(self.fuel_samples)>=2 and t-self.fuel_at<.35:
            a,x=self.fuel_samples[0];b,y=self.fuel_samples[-1]
            fuel_burning=b-a>=.10 and (x-y)/(b-a)>=.025
        onset=self.flame_on is not None and 0<=t-self.flame_on[0]<.60
        context=(self.weapon_mode=='sideburner' and not self.side_blocked) or (self.weapon_mode=='unknown' and not self.side_blocked) or fuel_burning or onset
        active=bool(request and self.inside(t) and fuel_ok and context and self.flame_on is not None)
        if active!=self.side_hold:self.say('Side Burner game-side request',active=active,mode=self.weapon_mode,fuel=self.fuel,request_age=t-self.request_at)
        if active and (not self.side_hold or self.side_start is None):self.side_start=t
        if not active:self.side_start=None
        self.side_hold=active
        if not request and self.request_open:self.request_open=False
        if not self.inside(t) or not fuel_ok:self.flame_on=None;self.pending_flame=None
        if self.pending_flame and t-self.pending_flame[0]>.65:self.pending_flame=None
    def close_disarm(self,t,reason):
        if not self.disarm:return
        self.disarm=None;self.pulse(t,'Disarm closing impact · '+reason,self.td((38,38,86,86)),.075,.28,100)
    def native(self,l,r,t):
        edge=bool(l or r) and not self.native_active;self.native_active=bool(l or r)
        if edge and self.seq and self.seq['kind']=='superman' and self.seq['start']+.18<=t<=self.seq['deadline']:self.close_sequence(t,'native impact candidate')
        if edge and self.disarm and self.disarm['earliest']<=t<=self.disarm['deadline']:self.close_disarm(t,'native rising edge in impact window')
        if t<self.native_until and (l or r) and self.debounce('elbow_native',t,.4):self.pulse(t,'Elbow native impact amplification',(0,0,cl(l*135/65535),cl(r*135/65535)),.05,.31,91)
    def tick(self,t):
        self.side_tick(t)
        if self.weapon_chain and (t-self.weapon_chain_at>=2 or self.inside(t)):self.reset_weapon_chain()
        if self.clock_limb and t>self.clock_limb['deadline']:self.clock_limb=None
        for key,v in list(self.paths.items()):
            if t-v['last']>self.GAP:self.paths.pop(key,None);self.end(key,v,t)
        c=self.creature
        if c and c['shake'] is not None and t>=c['shake']+.055:
            if not c['combat'] and self.combat_at<c['start'] and not self.inside(t):self.pulse(t,'Experimental creature stomp · camera anchor',(0,0,24,24),.045,.12,72)
            else:self.say('Creature stomp suppressed · combat/vehicle context')
            self.creature=None
        elif c and t>c['until']:self.creature=None;self.say('Creature stomp expired without camera anchor')
        self.jump_fallback_tick(t)
        ql=self.long_move
        if ql:
            if t>ql['deadline']:self.long_move=None
            elif ql['clock']>=ql['cue']-.035 or (t>=ql['due']+.16 and ql['clock']>=ql['cue']-.32 and t-ql['last_seen']<.45):
                self.last['long_impact']=t;self.pulse(t,'Independent long-move impact',self.td((50,50,100,100)),.13,.73,100);self.long_move=None
        q=self.seq
        if q and q['kind']=='suplex' and not q.get('fallback_used') and q['hits']==0 and t>=q.get('fallback_due',float('inf')):
            # Prefer the real Fury cue. Do not fire from a timer if the visual sequence vanished early.
            cue=q['fallback_clock'];visual=q.get('clock',0)>=cue-.13;fresh=t-q.get('last_seen',-1e9)<.55
            if visual and fresh:
                self.close_sequence(t,'bounded animation timing fallback');self.seq=None
            elif q['end'] is not None and not visual:q['fallback_used']=True;self.say('Takedown fallback cancelled · clip ended early')
        for name in ('melee','seq','shield'):
            a=getattr(self,name)
            if a and t>a['deadline']:setattr(self,name,None);self.say(name+' window expired')
        if self.disarm and t>=self.disarm['deadline']:self.close_disarm(t,'bounded timing fallback')
        if self.jump and self.jump.get('due') is not None and t>=self.jump['due']:
            j=self.jump;self.jump=None
            if t<=j['deadline'] and not self.inside(t) and self.jump_pulse(t,'Light jump tap'):pass
            else:self.say('Jump output blocked',inside=self.inside(t),late=t>j['deadline'])
        if self.jump and t>self.jump['deadline']:self.jump=None;self.say('Jump expired before completion')
        if self.equip_pending and t>=self.equip_pending:self.equip_pending=0;self.pulse(t,'Harpoon equip INTO +500ms',(0,0,0,72),.085,.08,82)
        if self.bail and t>=self.bail['heartbeat_at'] and not self.bail['heartbeat_done']:
            self.bail['heartbeat_done']=True;self.heartbeat={'start':t,'next':t,'pulse':t,'amp':26};self.say('Bailout medium heartbeat')
        if self.bail and t>=self.bail['until']:self.bail=None
        if self.fire and (t>=self.fire['until'] or (t-self.fire['start']>=1.10 and not self.live('fire'))):self.fire=None;self.say('Harpoon rope ended')
        if self.repair_instance is None and self.inside(t) and not self.live('repair_exit') and any(v['kind']=='repair' and v['start']>self.repair_last_exit for v in self.paths.values()):
            self.repair_instance={'allowed':True,'start':t,'last':t,'loop_seen':True,'ready':True,'key':None};self.say('Repair loop independently armed · late occupancy')
        if self.repair_instance:
            q=self.repair_instance
            moving=self.speed is not None and t-self.speed_at<1 and self.speed>.6
            if moving!=self.repair_moving:self.repair_moving=moving;self.say('Repair movement gate',moving=moving,speed=self.speed)
            if self.live('repair'):
                q['last']=t;q['loop_seen']=True
                if self.inside(t):q['allowed']=True;self.repair_ready(t,'live loop + occupancy')
            # Entry transition is the only gate. Loop presence merely pauses/resumes.
            active=q['ready'] and self.inside(t) and (self.live('repair') or (not q['loop_seen'] and t-q['start']<.55))
            self.repair_start=q['start'] if active and q['allowed'] and not moving else None
            if t-q['last']>20:self.repair_instance=None;self.repair_start=None
        a=self.interaction
        if a:
            if a['stage']=='decay':
                if t-a['end']>=.5:self.interaction=None
            elif t>a['deadline']:self.stop_interaction(t,'hard timeout')
            elif a['stage']=='loop':
                if self.live('interaction:'+a['fam']+':loop'):a['last_seen']=t
                # Not a normal end trigger: only a long absence protects against interruption.
                elif a['fam']!='fuel' and t-a['last_seen']>(4.5 if a['fam']=='zipline' else 1.5):self.stop_interaction(t,'interrupted / missed end fallback')
    @staticmethod
    def side_values(age):
        # Main motors only. Two light clicks then a 300 ms right ramp.
        if age<.045:return (0,0,0,5)
        if age<.075:return ZERO
        if age<.12:return (0,0,0,5)
        if age<.15:return ZERO
        right=5+45*min(1,max(0,(age-.15)/.30))
        left=0 if right<=30 else 5+5*min(1,max(0,(right-30)/20))
        return (0,0,cl(left),cl(right))
    def harpoon_fire_levels(self,t):
        age=t-self.fire['start']
        return (0,0,(100 if age% .10<.05 else 0) if age<1.10 else (26 if age%.13<.065 else 5),0)
    def sample(self,t):
        a=[];keep=[]
        for start,dur,fn,p,n in self.effects:
            if t-start<dur:
                keep.append((start,dur,fn,p,n))
                if t>=start:a.append((p,fn(t-start)))
        self.effects=keep
        if self.side_hold:a.append((40,self.side_values(max(0,t-(self.side_start if self.side_start is not None else t)))))
        if self.fire:
            a.append((84,self.harpoon_fire_levels(t)))
        if self.repair_start is not None:
            ph=(t-self.repair_start)%.64;a.append((12,(0,0,3 if ph<.075 else 1 if ph<.15 else 0,3 if .31<=ph<.385 else 1 if .385<=ph<.46 else 0)))
        if self.heartbeat:
            h=self.heartbeat;age=t-h['start'];p=max(0,min(1,(age-3)/5))
            if age>=8:self.heartbeat=None
            else:
                if t>=h['next']:h['pulse']=t;h['next']=t+.30+.95*p
                ph=t-h['pulse'];v=cl(h['amp']*(1-p)**1.65*(1 if ph<.075 else .52 if .105<=ph<.17 else 0))
                if v:a.append((8,(0,0,v,v)))
        if self.bail:
            b=self.bail;age=t-b['start'];h=12+8*math.sin(age*13)+5*math.sin(age*29+.4)+3*math.sin(age*7.1);settle=max(0,min(1,(age-1.4)/1.0));h=h*(1-settle)+4*settle;h*=max(0,1-max(0,age-2.4)/2.6);g=1 if b['getup'] is None else max(0,1-(t-b['getup']))
            a.append((94,(0,0,50 if age<.075 else cl(h*g),50 if age<.075 else 0)))
        if self.disarm:
            age=t-self.disarm['start'];v=cl(12*min(1,max(0,age/.65)));a.append((92,self.td((v,v,0,0))))
        if self.clock_limb and self.clock_limb['pending']:
            age=t-self.clock_limb['start'];v=cl(16*min(1,age/.65));a.append((92,self.td((v,v,cl(5+5*math.sin(age*31)) if age>.15 else 0,0))))
        if self.long_move:
            q=self.long_move;v=cl(40*min(1,max(0,(t-q['start'])/q['ramp'])))
            if t<q['deadline'] and q['end'] is None:a.append((92,self.td((v,v,0,0))))
        if self.seq and self.seq['hits']==0 and self.seq['end'] is None and self.seq['kind'] in ('suplex','neck','limb','generic','wall_start') and t<self.seq['deadline']:
            q=self.seq;age=t-q['start'];fade=max(0,min(1,(q['buildup_end']-t)/.55));v=cl((40 if q['kind']=='suplex' else 16 if q['kind'] in ('neck','limb') else 12)*max(0,min(1,age/q['ramp']))*fade)
            turb=cl((5+5*math.sin(age*31))*fade,10) if q['kind'] in ('neck','limb') and age>.15 else 0
            if v or turb:a.append((92,self.td((v,v,turb,0))))
        if self.interaction:
            q=self.interaction
            if q['stage']=='loop' and t>=q['loop']:a.append((35,self.interaction_values(q['fam'],max(0,t-q['loop']))))
            elif q['stage']=='decay':a.append((35,tuple(cl(v*max(0,1-(t-q['end'])/.5)) for v in q['last_levels'])))
        if not a:return ZERO,False
        p=max(x[0] for x in a);return tuple(max(v[i] for q,v in a if q==p) for i in range(4)),True
