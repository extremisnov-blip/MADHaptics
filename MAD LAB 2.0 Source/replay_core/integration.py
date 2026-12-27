"""One clock and output writer. Release 1.0.1 owns driving, Test 11 owns actions."""
import re
from arena_combat import Arena
from traversal import Actions
from adrenaline import Adrenaline, envelope as heartbeat_levels
from MaxObserver.audio_forward import BOOST_START, FLARE_FIRE
from MaxObserver.blast_cues import PRIMARY, SUPPORT
from refinements import smooth
from approved_actions import HybridEngine
SPECIAL=('Grand ·','Shotgun execution','Shiv ','Necksnap','Takedown','Disarm','Limb',
         'Master','Procedural ·','Dynamic wrestling','Closing trigger','Independent finisher')
BLAST_WINDOW=5.0
FOOT_SHOT='Shotgun shot'
SPECIAL_SHOTS=('Shotgun execution','Vehicle shotgun')
SHOT=(FOOT_SHOT,)+SPECIAL_SHOTS
WEAPON=('Harpoon ','Audio retract','Thunderstick ·','Sniper ','Vehicle shotgun')
COMBAT=('08 basic','Grand ·','Weapon 20','Melee','Shield','Shiv','Necksnap','Takedown','Counter','Disarm','Limb','Master','On-foot Thunderstick')
def combine(a,b):
    return tuple(map(max,a,b))

from refinements import SpeedPressure, Platform
from field08 import Engine as Gameplay, ZERO
from grand_design import family, leaf
from MadMax_HapticArbiter_Capture import GameplayMixer, HapticArbiter, segment, BOOST
from intensity_settings import OPTIONS, DEFAULTS, scale_native, scale_combat, scale_custom

CHOICES={k:tuple(v) for k,v in OPTIONS.items()}
CHOICES.update(adrenaline=('full','falls','off'),road=("refined","classic"),redirect=("on","off"),pressure=('on','off'),climbing=('on','off'),impulses=('all','vehicle','foot','off'),shotgun=('full','75%','50%'),sniper=('full','75%','50%'))
INITIAL=dict(DEFAULTS,adrenaline="full",road="refined",redirect="on",pressure='on',climbing='on',combat_intensity='default',telegraph_intensity='off',impulses='all',shotgun='full',sniper='full')
FOOT=re.compile(r'^sk012_mmax_fb[yp]_(?:gn_(?:idle_relax_add_(?:exist|breathe)|walk_|jog_|run_|sprint|fall_)|tr_jump_)')

COUNTERS=('Normal counter confirmation','Perfect parry confirmation')
for key in ('drink','fuel','refill','jump','flash','zipline','strong_zipline','combat_triggers','vehicle_triggers','movement_triggers'):
    CHOICES[key]=('on','off')
    INITIAL[key]='on'
CHOICES.update(counter=('full','75%','50%','off'),output=('normal','adapt'),backend=('minput','x1nput','minput-xinput','minput-sdl'))
INITIAL['strong_zipline']='off'
INITIAL.update(counter='full',output='normal',backend='minput')
CHOICES.update(driving_design=('texture','legacy'),drive_strength=('lowest','low','default','recommended','high','very_high','calculated'),drive_cruise=('on','off'),drive_turbulence=('on','off'),drive_strong_climb=('on','off'))
INITIAL.update(driving_design='legacy',drive_strength='default',drive_cruise='off',drive_turbulence='on',drive_strong_climb='off')
for key in ('shotgun','sniper'):CHOICES[key]+= ('native','off')

class Engine(Gameplay):
    def __init__(self,log):
        super().__init__(log)
        self.adrenaline=Adrenaline()
        self.surge=SpeedPressure()
        self.platform=Platform()
        self.position='unknown'
        self.evidence_at=self.last_conflict=self.last_report=self.blast_at=self.origin_at=-1e9
        self.transition_until=self.sniper_until=self.launch_at=-1e9
        self.car_key=None
        self.last_car_hit=-1e9
        self.last_trace=None
        self.last_gear=None
        self.tele=GameplayMixer()
        self.aim_until=self.aim_closed=self.repair_after=-1e9
        self.repair_outside=False
        self.has_driven=False
        self.focus_until=self.mix_time=self.blast_end=self.rise_at=-1e9
        self.envelope=1.
        self.previous_road=ZERO
        self.routed=[0.,0.]
        self.paired_at=-1e9
        self.focused=False
        self.valley=None
        self.last_amp=0
        self.flare_at=-1e9
        self.finish_effects=[]
        self.break_audio=self.break_hit=self.break_seen=-1e9
        self.final_seen=self.final_blocked=-1e9
        self.final_origin=None
        self.weapon_mute=-1e9
        self.hardware_channels=4
        self.approved=HybridEngine(self._approved_note)
        self.approved_output=(ZERO,"none",[])
        self.approved_candidates=[]
        self.approved_owner="none"
        self.approved_names=[]
        self.approved_priority=-1
        self.approved_base_priority=0
        self.approved_active=False
        self.boost_haptics=True
        self.evade_enabled=True
        self.last_boost_identity=None
        self.last_boost_signature=None
        self.last_boost_event_at=-1e9
        self.configure({})
    def _approved_note(self,now,event,**data):
        self.say(event,at=round(float(now),4),**data)
    def _sync_approved_occupancy(self,t):
        # Reuse Arbiter's already-tested player occupancy state as an additional
        # authority for the isolated action state machines, especially foot-shot gating.
        if self.position in ('driver','sniper') or self.drive.driving:
            self.approved.bailout.position='sniper' if self.position=='sniper' else 'driver'
            self.approved.bailout.vehicle=True
            self.approved.bailout.vehicle_at=t
            self.approved.bailout.camera_inside=True
        elif self.position=='foot':
            self.approved.bailout.position='foot'
            self.approved.bailout.vehicle=False
            self.approved.bailout.vehicle_at=t
            self.approved.bailout.camera_inside=False
    def _approved_candidate_levels(self,levels,name):
        """Apply production settings/projection to one action candidate.

        The candidate is subsequently submitted to self.effects, so the established
        Arbiter priority stack performs the only effect arbitration.
        """
        levels=tuple(levels)
        if not any(levels) or name=="Vehicle boost":return ZERO
        if name.startswith("Stealth strangle") and not self.strangle_enabled:return ZERO
        if name in ("Shotgun shot","Shotgun execution"):
            choice=self.cfg.get('shotgun','full')
            if choice in ('off','native'):return ZERO
            if choice!='full':
                gain=float(choice[:-1])/100.0
                levels=tuple(round(v*gain) for v in levels)
            kind='combat'
        else:
            if name=="Evade movement" and not self.evade_enabled:return ZERO
            kind='combat' if name.startswith('Stealth strangle') else 'movement'
        levels=scale_custom(levels,self.legacy.custom_intensity)
        if name.startswith("Low-object crate stomp") and self.output_mode()=="adapt":
            # All four channels carry the same hit. Do not add its duplicate to the mains.
            return (0,0,levels[2],levels[3])
        if name.startswith("Jimmy Bar") and self.output_mode()=="adapt":
            lt,rt,left,right=levels
            if self.cfg.get('movement_triggers','on')=='off':lt=rt=0
            return (0,0,right,max(lt,rt))
        if name=="Stealth strangle tension" and self.output_mode()=="adapt":
            lt,rt,left,right=levels
            if self.cfg.get('combat_triggers','on')=='off':lt=rt=0
            return (0,0,max(left,lt),max(right,rt))
        return self.project(levels,kind)
    def _approved_levels(self,t):
        """Compatibility diagnostic for older test harnesses; production uses candidates."""
        levels,owner,names=self.approved_output
        if not any(levels):return ZERO,False
        projected=self._approved_candidate_levels(levels,owner)
        return projected,bool(any(projected))

    def configure(self,values):
        self.stronger_final_blows=values.get('stronger_final_blows',True)
        if values.get('output')=='mix':values=dict(values,output='adapt')
        self.cfg={k:values[k] if values.get(k) in choices else INITIAL[k] for k,choices in CHOICES.items()}
        self.legacy=HapticArbiter(**{k:self.cfg[k] for k in OPTIONS})
        self.drive.fifth_gear_intensity=self.cfg['fifth_gear_intensity']
        self.drive.new_driving=self.cfg['driving_design']=='texture'
        self.drive.dev_mix=values.get('trigger_strength')=='dev_mix'
        self.drive.trigger_gain={'lowest':.50,'low':.75,'default':1.,'high':1.50,'very_high':2.}.get(values.get('trigger_strength'),1.)
        self.drive.calculated=self.cfg['drive_strength']=='calculated'
        self.drive.drive_strength='recommended' if self.drive.calculated else self.cfg['drive_strength']
        self.drive.live_mode=self.drive.new_driving and self.drive.drive_strength=='recommended'
        from food25 import offsets
        self.food_offsets=offsets(values)
        from food25 import schedule
        self.food_plan=schedule(values)
        self.food_enabled=values.get('food',True)
        self.reload_enabled=values.get('shotgun_reload',True)
        self.actions=Actions(values)
        self.boost_haptics=bool(values.get('boost_haptics',True))
        self.drive.boost_haptics=self.boost_haptics
        self.evade_enabled=values.get('evade','on') not in ('off',False)
        self.drive.strong_ramming=values.get("strong_ramming",False)
        self.arena=Arena(values.get('topdog',True),self.cfg['counter'])
        self.strangle_enabled=values.get('strangle',True)
        self.drive.drive_cruise=self.cfg['drive_cruise']=='on'
        self.drive.drive_turbulence=self.cfg['drive_turbulence']=='on'
        self.drive.drive_strong_climb=self.cfg['drive_strong_climb']=='on'
        self.drive.strong_rpm=self.drive.live_mode and self.drive.calculated and values.get('strong_rpm',False)
        self.drive.top_pressure=self.drive.live_mode and self.drive.calculated and values.get('top_pressure',False)
        self.drive.drive_texture.reset()
        self.drive.drive_texture.strong_rpm=self.drive.strong_rpm
        self.tele.clear()
        self.tele.telegraph_intensity=self.cfg['telegraph_intensity']
    def _position(self,state,t,source):
        if t<self.evidence_at:return
        self.evidence_at=t
        if state==self.position:return
        self.say('Occupancy',previous=self.position,state=state,source=source)
        previous=self.position
        if state=='foot':
            self.aim_until=-1e9
            self.repair_outside=bool(self.repair_start is not None or self.live('repair'))
        elif state in ('driver','sniper') and previous not in ('driver','sniper'):
            if self.has_driven and (self.repair_outside or self.live('repair')):
                self.repair_after=t+2
            self.repair_outside=False
            self.has_driven=True
        if state=='foot':
            self.focus_until=-1e9
            self.previous_road=ZERO
            self.envelope=1.
        self.position=state
        driving=state=='driver'
        if self.drive.driving!=driving:
            self.surge=SpeedPressure()
            self.drive.update(dict(type='mode',driving=driving,bootstrap=(source=='telemetry' or previous=='sniper')),t)
            self.last_gear=None
            self.car_key=None
        if state!='foot':self.tele.clear()
        # Expired occupancy evidence does not invalidate confirmed traversal.
        if state in ('driver','sniper'):self.actions.interrupt();self.approved.evade.cancel()
        if state!='sniper':self.sniper_press=-1e9
    def inside(self,t):
        if self.position!='unknown':return self.position in ('driver','sniper')
        return self.camera_inside and self.vehicle is True and t-self.vehicle_at<1
    def anim(self,row,t):
        self._sync_approved_occupancy(t)
        self.approved.process(dict(row,type='animation_playback'),t)
        if self.arena.anim(row,t):return
        w=row.get('weight',1)
        if isinstance(w,(float,int)) and w>=.15:
            clips=[p.lower().replace(chr(92),'/') for p in row.get('clip_paths') or ()]
            if clips:
                if any('/mmax/combat/armed/' in p and '_2h_attack_' in p and
                       p.endswith('_breakage.ban') for p in clips):
                    if t-self.break_seen>.45:
                        self._weapon_break(t,'Max breakage animation')
                    self.break_seen=t
                harpoons=[p.split('/')[-1] for p in clips if '/chumbucket/' in p and 'harpoon_' in p]
                if any(any(x in p for x in ('unequip','harpoon_fire','to_hide','reload','reelin','retract')) for p in harpoons):
                    self.aim_until=-1e9
                    self.aim_closed=t
                    self.equip_pending=0
                elif t-self.aim_closed>.12 and any('harpoon_equip' in p for p in harpoons):
                    self.aim_until=t+.65
                elif t<=self.aim_until and any('harpoon_idle' in p for p in harpoons):
                    self.aim_until=t+.65
            for p in clips:
                if '/mmax/' not in p:continue
                n=p.rsplit('/',1)[-1]
                self.actions.anim(self,n,t,row)
                if self.cfg['climbing']=='on' and '_wi_platform_' in n:self.platform.anim(self,t,n,row)
                if '/vehicle/' in p:
                    if 'shotgun_' in n and any(x in n for x in ('aim','draw','equip','fire')):
                        self.focus_until=t+.24
                    if any(x in n for x in ('_vg_exit_','_vg_abandon_','_pulled_out_exit','_pulled_out_land','_pulled_out_flight')):
                        self.transition_until=t+.22
                        self._position('foot',t,n)
                    elif '_vg_enter_' in n:
                        if '_sit' in n:self._position('driver',t,n)
                        elif self.position!='driver':
                            self.transition_until=t+.25
                            if self.position=='unknown':self._position('foot',t,'entry pending')
                    elif 'sniper_disengage_into_rear' in n:
                        self.transition_until=t+.25
                        self._position('foot',t,n)
                    elif 'sniper_' in n and t>=self.transition_until:
                        if 'into_driver' in n:
                            self.sniper_until=t
                            self._position('driver',t,n)
                        else:
                            self.sniper_until=t+.45
                            self._position('sniper',t,n)
                    elif ('_vg_drive_' in n or '_seat_' in n) and t>=max(self.transition_until,self.sniper_until):
                        self._position('driver',t,n)
                elif FOOT.search(n) or ('/combat/' in p and family(p) and '_seat_' not in n and 'incar' not in n):
                    self._position('foot',t,n)
        super().anim(row,t)
        if self.live('repair_exit'):
            self.repair_after=-1e9
            self.repair_outside=False
        elif self.position=='foot' and self.live('repair'):
            self.repair_outside=True
        self.observe_adrenaline(row,t)
    def _repair_allowed(self,t):
        if self.position=='unknown':return super()._repair_allowed(t)
        return self.inside(t) and not self.repair_drive and not (self.speed is not None and t-self.speed_at<1 and self.speed>.6)
    def pad_sample(self,s,t):
        pressed=bool(s and (s.get('rt') or 0)>=30)
        if pressed and not getattr(self,'sniper_held',False) and self.position=='sniper':
            self.sniper_press=t
        self.sniper_held=pressed
        self.approved.pad(s,t)
        if s and self.drive.driving:
            self.drive.update(dict(type='input',lt=s.get('lt') or 0,rt=s.get('rt') or 0,steer=s.get('lx') or 0),t)
    def event(self,row,t):
        self._sync_approved_occupancy(t)
        if row.get('type')!='vehicle_telemetry':self.approved.process(row,t)
        typ=row.get('type');n=row.get('name');d=row.get('details') or {}
        if typ=='game_event' and n=='cam.activate.wasteland.exploration.narrow':
            self.actions.camera=t
            if self.actions.ladders and 0<=t-self.actions.pending_entry<=.18:
                self.actions.enter(self,t)
        if (typ=='vehicle_telemetry' and str(row.get('id'))=='9' and self.position=='sniper'
                and d.get('vehicle_match',row.get('vehicle_match',True)) is not False
                and row.get('eligible',d.get('eligible',True)) is not False
                and (not d.get('vehicle') or self.car_key in (None,d['vehicle']))):
            self._sniper_shot(t)
        if n in ('ply.on.damage','ply.parry.failed'):self.arena.interrupt();self.actions.interrupt();self.approved.evade.cancel()
        if (typ=='vehicle_telemetry' and str(row.get('id'))=='0'
                and self.position=='driver' and self.drive.driving and self.drive.traversal
                and row.get('eligible',d.get('eligible',True)) is not False
                and d.get('vehicle_match',row.get('vehicle_match',True)) is not False
                and (not d.get('vehicle') or self.car_key in (None,d['vehicle']))):
            stamp=(row.get('agent_utc_ms') or row.get('host_utc_ms') or
                   row.get('event_time_elapsed_ms') or row.get('host_ms'))
            identity=(stamp,d.get('caller_rva'),d.get('thread_id'),d.get('vehicle')) if stamp is not None else None
            signature=(d.get('caller_rva'),d.get('thread_id'),d.get('vehicle'))
            duplicate=(identity is not None and identity==self.last_boost_identity)
            duplicate=duplicate or (signature!= (None,None,None) and signature==self.last_boost_signature
                                    and 0<=t-self.last_boost_event_at<.120)
            duplicate=duplicate or (identity is None and signature==(None,None,None)
                                    and 0<=t-self.last_boost_event_at<.120)
            if duplicate:
                self.say('Boost telemetry duplicate suppressed',elapsed_ms=round((t-self.last_boost_event_at)*1000))
            else:
                self.last_boost_identity=identity
                self.last_boost_signature=signature
                self.last_boost_event_at=t
                if self.boost_haptics:
                    if self.drive.pulse('boost',BOOST,t,0,confirmed=True):
                        self.say('Universal boost confirmed by telemetry ID 0',event_identity=identity,signature=signature)
                else:self.say('Boost haptics disabled; telemetry retained')
        if typ=='vehicle_telemetry' and str(row.get('id'))=='1' and self.position=='driver':
            self.drive.ram(t)
        if self.platform.live and (n=='ply.on.damage' or typ=='combat_move'):self.platform.cancel(self,t)
        if self.drive.driving and d.get('vehicle') and self.car_key in (None,d['vehicle']):
            if typ=='weapon_signal_candidate' and n=='engine_start_candidate':
                self.drive.update(dict(type=n,vehicle=d['vehicle']),t)
                self.say('Release engine start observed')
                return
            if typ=='graph_output' and d.get('vehicle_match') and n in (
                    'OnCollisionImpact','OnCollisionImpactUnderside','OnCollisionSlide',
                    'OnCollisionRoll','PlayCollisionEffect'):
                result=self.drive.update(dict(type='graph',name=n,eligible=True,
                    player_context=True,vehicle=d['vehicle']),t)
                self.say('Release vehicle graph',event=n,result=result)
        if typ=='weapon_signal_candidate' and n in ('arbiter_vehicle_state','player_vehicle_speed'):
            key=d.get('vehicle');v=d.get('value')
            if key and isinstance(v,(int,float)):
                if self.position=='unknown' and t>self.transition_until and self.inside(t) and n=='arbiter_vehicle_state' and d.get('state')=='gear':
                    self._position('driver',t,'telemetry')
                if self.drive.driving:
                    if self.car_key!=key:
                        if n=='player_vehicle_speed':return
                        if self.car_key is not None:
                            self.drive.update(dict(type='mode',driving=True,reset=True,bootstrap=True),t)
                            self.say('Release vehicle identity reset')
                        self.surge=SpeedPressure()
                        self.car_key=key
                    if n=='player_vehicle_speed':
                        self.surge.observe(t,v,self.drive.gear,any(self.drive.readings('boost',t,.25)))
                    self.drive.update(dict(type='state' if n=='arbiter_vehicle_state' else 'motion_speed_candidate',
                        name=d.get('state'),value=v,context=key),t)
        if typ=='player_vehicle_candidate' and self.position!='unknown' and bool(d.get('inside'))!=self.inside(t):
            if t-self.last_conflict>.75:
                self.last_conflict=t
                self.say('Occupancy disagreement',legacy=d.get('inside'),selected=self.position)
            # Retain the observation without letting a stale pointer cancel jumps or repair.
            self.vehicle=d.get('inside');self.vehicle_at=t
            return
        if typ=='game_event' and n=='signature_sniper_rifle.show':
            self.sniper_until=t+.45
            self._position('sniper',t,n)
        if self.cfg['telegraph_intensity']!='off' and not self.inside(t):
            if typ=='parry_progress' and isinstance(d.get('remaining'),(int,float)):
                self.tele.update(dict(type=typ,remaining=d['remaining']),t,t)
            elif typ=='unblockable_icon':self.tele.update(row,t,t)
            elif n in ('ply.counter.ready','ply.limb_breaking_counter.ready','ply.counter.executed'):self.tele.clear()
        super().event(row,t)
    def adrenaline_start(self,t,amp,source):
        mode=self.cfg['adrenaline']
        if mode=='off' or self.special(t):return
        if mode=='falls' and source not in ('fall','bailout'):return
        if self.adrenaline.trigger(t,amp,source):
            self.say('Adrenaline started',source=source,amp=amp)
    def start(self,key,k,p,t,clock,dur):

        super().start(key,k,p,t,clock,dur)
        if k in ('land_heavy','land_critical'):
            self.adrenaline_start(t,42 if k=='land_heavy' else 60,'fall')
        # Existing fall heartbeat belongs to the new shared envelope.
        if k in ('land_heavy','land_critical'):
            self.fall_heartbeat=self.heartbeat=None
    def observe_adrenaline(self,row,t):
        if not isinstance(row.get('weight',1),(float,int)) or row.get('weight',1)<.15:return
        paths=row.get('clip_paths') or []
        names={raw.lower().replace(chr(92),'/') for raw in paths}
        names={p for p in names if '/mmax/' in p and '/vehicle/' not in p}
        state=self.adrenaline
        for path in names:
            n=path.rsplit('/',1)[-1]
            if '_cu_react_hit_car_' in n and n.endswith(('_front.ban','_back.ban')):
                prev=state.paths.get(path,-1e9)
                state.paths[path]=t
                if t-prev>.5 and not self.inside(t):
                    # An actual Max knockdown supersedes an interrupted melee sequence.
                    if self.special(t) or self.melee:
                        self._cancel(t,'vehicle knockdown')
                        self.authored_clips.clear()
                        self.seq=self.long_move=self.clock_limb=self.melee=None
                        self.disarm=self.shield=self.finisher_claim=self.procedural=self.wrestle=None
                        self.effects=[e for e in self.effects if not e[4].startswith(SPECIAL+COMBAT+('Grand temporary',))]
                    if 0<=t-self.last_car_hit<.35 and not any(e[4]=='Max struck by vehicle' for e in self.effects):
                        self.vehicle_impact(t)
                    self.adrenaline_start(t,60,'vehicle reaction')
            elif '_gn_getup_' in n:
                clock=row.get('clock_s') or 0
                dur=row.get('duration_s') or 0
                if dur>0 and clock>=dur*.80 and t-clock>state.last:
                    state.recover(t)
            elif t-state.last>.65 and re.search(r'_(?:gn_(?:idle_relax_add_(?:exist|breathe)|walk_|jog_|run_|sprint)|cn_run|cu_evade_to_(?:idle|run))',n) and '_add_blank' not in n:
                state.recover(t)
    def _drink_start(self,*args,**kwargs):
        if self.cfg['drink']=='on':return super()._drink_start(*args,**kwargs)
    def interaction_phase(self,fam,*args,**kwargs):
        key={'zipline':'zipline','water_low':'refill','water_tap':'refill','fuel':'fuel','drink':'drink'}.get(fam)
        if key and self.cfg[key]=='off':return
        return super().interaction_phase(fam,*args,**kwargs)
    def jump_pulse(self,*args,**kwargs):
        if self.cfg['jump']=='off':return False
        return super().jump_pulse(*args,**kwargs)
    def output_mode(self):
        if self.hardware_channels==2 and self.cfg['output']=='normal':return 'adapt'
        return self.cfg['output']
    def project(self,v,kind):
        lt,rt,l,r=v
        if kind in ('vehicle','movement','combat') and self.cfg[kind+'_triggers']=='off':
            lt=rt=0
        mode=self.output_mode()
        if mode=='normal':return (lt,rt,l,r)
        if mode=='adapt' and kind=='counter':return (0,0,l,max(r,lt,rt))
        if mode=='adapt' and kind=='combat':return (0,0,l,r)
        if mode=='adapt' and kind=='movement' and getattr(self,'interaction25',False):
            # Preserve the existing body impact. A trigger-only balloon needs translation.
            return (0,0,max(l,lt),max(r,rt))
        if mode=='adapt' and kind=='road' and self.drive.live_mode:
            # Keep a distinct acceleration accent even when the body pulse masks RT.
            tx=self.drive.drive_texture
            accent=0
            if self.drive.calculated and tx.kick_at is not None and tx.boost_at is None and rt:
                if tx.reinforced:accent=round(.88*rt)
            return (0,0,max(l,round(.32*lt)),max(r,round(.55*rt),accent))
        if mode=='adapt' and kind=='road':
            return (0,0,max(l,round(lt*.32)),max(r,round(rt*.43)))
        from minput import project
        return project((lt,rt,l,r),2,True)
    def effect(self,t,name,duration,fn,priority,delay=0):
        if name=='Thunderstick · delayed trigger sweep':self.launch_at=t
        if name.startswith('Flashlight click') and self.cfg['flash']=='off':return
        if name.startswith(('Rolling landing','Audio jump','Non-damaging landing')) and self.cfg['jump']=='off':return
        if name in COUNTERS:
            choice=self.cfg['counter']
            if choice=='off':return
            factor={'full':1,'75%':.75,'50%':.5}[choice]
            old=fn
            duration*=factor
            fn=lambda a:tuple(round(x*factor) for x in old(a/factor))
        key='sniper' if name.startswith('Sniper ') else 'shotgun' if name.startswith(SHOT) else None
        if key and self.cfg[key] in ('native','off'):
            if self.cfg[key]=='off':
                self.weapon_mute=max(self.weapon_mute,t+delay+duration+.55)
            return
        if key and self.cfg[key]!='full':
            gain=float(self.cfg[key][:-1])/100
            original=fn
            fn=lambda a:tuple(round(v*gain) for v in original(a))
        elif name.startswith('08 basic '):
            original=fn
            label=name.split()[-1]
            fn=lambda a:scale_combat(original(a),self.cfg['combat_intensity'],label,80 if label=='heavy' else 68)
        super().effect(t,name,duration,fn,priority,delay)
        if t==self.final_at or t+delay==self.final_at:
            if name.startswith(('Grand ·','Shotgun execution','Melee Fury impact 2','Shiv ','Closing trigger')):
                self.finish_effects=[e for e in self.finish_effects if e[0]+e[1]>t]
                self.finish_effects.append(self.effects[-1])
    def _weapon_break(self,t,source):
        if (not self.basic_enabled or self.inside(t) or t-self.break_hit<.85
                or (self.grand and not self.grand['closed'])):return
        self.break_hit=t
        self.pulse(t,'Grand · weapon break',(100,100,100,100),.070,.500,100)
        self.say('Weapon break confirmed',source=source)

    def _pair_break(self,t):
        # The FMOD event and player weapon contact can arrive in either order.
        if (0<=t-self.break_audio<=.15 and 0<=t-self.weapon_chain_at<=.15
                and 0<=t-self.weapon_attack_at<=.65):
            self._weapon_break(t,'weapon_break and player contact')

    def weapon_chain_hit(self,i,t,hit_count=None):
        super().weapon_chain_hit(i,t,hit_count)
        if self.weapon_chain_at==t:self._pair_break(t)

    def audio(self,row,t):
        self._sync_approved_occupancy(t)
        self.approved.process(dict(row,type='audio_playback'),t)
        if row.get('result')==0 and not row.get('paused'):
            name=str(row.get('name') or '').lower().replace(chr(92),'/').split('/')[-1]
            if row.get('identity_route')=='event_getInfo':
                if name=='weapon_break':
                    self.break_audio=t
                    self._pair_break(t)
                self.actions.audio(self,name,t)
            self.arena.audio(name.removesuffix('.wav').removesuffix('.mp3').removeprefix('snd_'),t)
        if row.get('result')==0 and not row.get('paused') and row.get('identity_route') in ('event_getInfo','sound_getName'):
            cue=leaf(row.get('name')).removesuffix('.mp3')
            if (cue==FLARE_FIRE and t-self.flare_at>.65 and not self.inside(t)
                  and not self.special(t)):
                self.flare_at=t
                self.pulse(t,'Flare signal fire',(25,90,30,65),.035,.16,78)
            self.platform.audio(self,t,cue)
            if cue in PRIMARY and not self.native_special(t) and t-self.blast_at>.25:
                self.blast_at=t
                if 0<=t-self.rise_at<=.18 and self.native_run:
                    self.blast_end=self.rise_at+BLAST_WINDOW
                    self.paired_at=t
                self.say('Blast primary',cue=cue,paired=t<self.blast_end)
            elif cue in SUPPORT and 0<=t-self.blast_at<=.25:
                self.say('Blast corroboration',cue=cue)
        # Max-specific impact sample only. Never turn a generic car/NPC sound into a hit.
        if (row.get('result')==0 and not row.get('paused') and
            row.get('identity_route') in ('sound_getName','event_getInfo') and
            re.fullmatch(r'max_hit_by_car_\d+',leaf(row.get('name')))):
            if t-self.last_car_hit<.55:return
            self.last_car_hit=t
            if self.platform.live:self.platform.cancel(self,t)
            if self.inside(t) or self.grand or self.melee or self.authored_claim(t) or any(x[4].startswith(SPECIAL_SHOTS+COMBAT) and x[0]+x[1]>t for x in self.effects):
                self.say('Pedestrian impact withheld',cue=row['name'])
                return
            self.vehicle_impact(t)
            return
        super().audio(row,t)
    def vehicle_impact(self,t):
        self.effect(t,'Max struck by vehicle',.34,
                lambda a:(0,0,52,78) if a<.055 else
                    (0,0,round(72*(1-(a-.055)/.285)**1.4),round(34*(1-(a-.055)/.285)**2)),96)
    def special(self,t):
        if self.actions.combat(t) is not None or self.arena.live(t) or t-self.arena.close<.12:return True
        # Include scheduled closing pulses and the gaps before delayed hits.
        return bool(self.grand or self.authored_claim(t) or self.procedural or
                    (self.wrestle and self.wrestle['active']) or
                    any(e[0]+e[1]>t and e[4].startswith(SPECIAL) for e in self.effects))

    def native_special(self,t):
        # Protect the quiet interval between a confirmed neck crack and its delayed impact.
        if getattr(self,'strangle_enabled',True):
            s=self.approved.stealth
            if -.101<=t-s.snap_at<.515 or (s.phase in ('into','start') and not s.closed and 0<=t-s.last<.19):
                return True
        if self.actions.combat(t) is not None or self.arena.live(t) or t-self.arena.close<.12:return True
        # Release only the output lock. A newly armed animation owns its
        # silent phases even if an earlier final pulse is still decaying.
        if not self.special(t):return False
        if t<self.final_at+.50 or self.authored_claim(t) or self.procedural:return True
        if self.wrestle and self.wrestle['active']:return True
        q=self.grand
        if q and not (q.get('closed') and q.get('last_impact')==self.final_at
                      and q.get('path')==self.final_path):return True
        return any(e[0]+e[1]>t and e[4].startswith(SPECIAL) and e not in self.finish_effects
                   for e in self.effects)

    def policy(self,t,claim):
        special=self.native_special(t)
        active=[e for e in self.effects if t<e[0]+e[1]]
        if self.approved_active:
            active.extend((t,.001,None,self.approved_priority,n) for n in self.approved_names)
        if not special and t>=self.final_at+.50:
            active=[e for e in active if e not in self.finish_effects and e[4]!='Grand temporary hum']
            if not active and self.special(t):claim=False
        # On-foot recoil contributes levels only. It cannot open or close a
        # native route, even during the delay before its first sample.
        others=[e for e in active if not e[4].startswith(FOOT_SHOT)]
        if active and not others and not special:
            claim=bool(self.reservation(t))
        names=[e[4] for e in others]
        shot=not special and any(n.startswith(SPECIAL_SHOTS) for n in names)
        weapon=bool(self.fire or self.equip_pending or any(n.startswith(WEAPON) for n in names))
        # Ordinary punches never reserve native output. Keep any overlapping
        # protected owner authoritative, including a silent special.
        punches={'08 basic light','08 basic heavy'}
        owners=[n for n in names if n not in punches and n!='Grand weapon impact'
                and not n.startswith('Weapon 20 ·')]
        combat=bool(special or any(n.startswith(COMBAT) for n in owners))
        if len(owners)<len(names) and not owners and not special:
            claim=False
        side=bool(self.side_hold and self.inside(t) and not weapon and not combat)
        movement=bool(self.platform.live or self.pending_land or (names and all(
            n.startswith(('Platform ','Evade movement','Flashlight','Audio jump','Rolling landing',
                          'Non-damaging landing','Max struck by vehicle','Zipline')) for n in names)))
        locked=bool(not shot and (combat or weapon or (claim and not side and not movement and
                    not self.reservation(t))))
        if not special and not weapon and not combat and not self.inside(t):
            if self.interaction or getattr(self,'trial25',False) or any(n.startswith(('Jimmy Bar','Low-object crate stomp','Bailout body-roll','Door ','Drink','Canteen','Fuel','Food')) for n in names):
                locked=False
        return locked,weapon,side,shot
    def native(self,l,r,t,call_ms=None):
        running,eligible=self.native_run,self.native_eligible
        if max(l,r)>0 and (not running or max(l,r)-self.last_amp>=7864):
            self.arena.native(t)
            self.actions.native(self,t)
        super().native(l,r,t) # Always feed raw requests to gameplay detectors.
        amp=max(l,r)
        if not amp:
            self.rise_at=self.blast_end=-1e9
            self.valley=None
        else:
            locked=self.policy(t,bool(self.reservation(t)))[0]
            self.native_eligible=(eligible if running else True) and not locked
            if not running:self.origin_at=t
            if amp<self.last_amp:self.valley=amp
            if running and self.last_amp<6554<=amp and t-self.origin_at<.09:
                self.contact_edge(t,amp)
            if not running or (self.valley is not None and amp-self.valley>=7864):
                self.rise_at=t
                self.contact_edge(t,amp)
                self.valley=None
                if self.paired_at<self.blast_at and 0<=t-self.blast_at<=.18:
                    self.blast_end=t+BLAST_WINDOW
                    self.paired_at=self.blast_at
        if self.native_special(t):
            self.blast_end=self.blast_at=self.rise_at=-1e9
        self.last_amp=amp
    def tick(self,t):
        self.approved_output=self.approved.tick(t)  # diagnostic aggregate only
        self.approved_candidates=list(self.approved.last_candidates)
        self.approved_owner=self.approved_output[1]
        self.approved_names=self.approved_output[2]
        self.approved_priority=max((int(p) for p,levels,name in self.approved_candidates if any(levels)),default=-1)
        if self.position!='unknown' and t-self.evidence_at>2.5 and t>self.transition_until:
            self._position('unknown',t,'animation timeout')
        self.platform.update(self,t)
        super().tick(t)
        if t<self.repair_after:
            self.repair_start=None
        elif self.repair_start is not None:
            self.repair_start=max(self.repair_start,self.repair_after)
        if self.cfg['jump']=='off':self.pending_land=None
        h=self.heartbeat
        if h:
            self.adrenaline_start(h['start'],h['amp'],'bailout')
            self.heartbeat=self.fall_heartbeat=None
        if self.special(t) and self.adrenaline.heart:
            self.say('Adrenaline stopped',reason='special sequence',age=t-self.adrenaline.heart['start'])
            self.adrenaline.cancel()
    def reservation(self,t):
        return super().reservation(t)+(['Platform pull'] if self.platform.live else [])
    def sample(self,t):
        # New action state machines supply individual candidates to Arbiter's
        # established effect queue. Priority selection happens only in super().sample.
        active_existing=[x for x in self.effects if x[0]<=t<x[0]+x[1]]
        base_priority=max((x[3] for x in active_existing),default=0)
        if self.grand:base_priority=max(base_priority,92)
        if getattr(self,'procedural',None):base_priority=max(base_priority,92)
        if any(getattr(self,k,None) for k in ('disarm','clock_limb','long_move','seq')):base_priority=max(base_priority,92)
        # Base claims that do not live in the timed effect list retain the old
        # conservative priority reservation (e.g. native/basic/drive claims).
        if base_priority==0 and (self.authored_claim(t) or getattr(self,'drive_claim',False) or
                                 (self.wrestle and self.wrestle.get('active'))):
            base_priority=95
        action_sequence=self.actions.combat(t)
        arena_sequence=None if action_sequence is not None else self.arena.sample(t)
        if action_sequence is not None:base_priority=max(base_priority,70)
        if arena_sequence is not None:base_priority=max(base_priority,100)

        virtual=[];approved_rows=[]
        for priority,levels,name in self.approved_candidates:
            projected=self._approved_candidate_levels(levels,name)
            if not any(projected):continue
            approved_rows.append((int(priority),tuple(projected),str(name)))
        # A stale reservation with no actual queue entry must not eat a confirmed interaction.
        if (not active_existing and not self.inside(t) and not self.native_special(t)
                and approved_rows and all(n.startswith(('Jimmy Bar','Low-object crate stomp','Bailout body-roll','Evade movement')) for _,_,n in approved_rows)):
            base_priority=0
        # Do not inject a lower-priority action into a frame already owned by a
        # non-queue authored/native claim. The old priority stack treated that
        # claim as a reservation even when it had no visible sample this frame.
        for priority,levels,name in approved_rows:
            if priority>=base_priority:
                virtual.append((t,0.002,lambda age,v=levels:v,priority,name))

        self.effects.extend(virtual)
        try:
            out,claim=super().sample(t)
        finally:
            virtual_ids={id(x) for x in virtual}
            self.effects=[x for x in self.effects if id(x) not in virtual_ids]

        self.approved_base_priority=base_priority
        approved_top=max((p for p,_,_ in approved_rows),default=-1)
        self.approved_active=bool(approved_rows and approved_top>=base_priority)
        self.approved_priority=approved_top if self.approved_active else -1
        self.approved_names=[n for p,_,n in approved_rows if p==approved_top] if self.approved_active else []
        self.approved_owner='+'.join(self.approved_names) if self.approved_names else 'none'

        def merged(values,priority=None):
            priority=base_priority if priority is None else priority
            if not self.approved_active:return tuple(values)
            if self.approved_priority>priority:return tuple(out)
            if self.approved_priority==priority:return combine(tuple(values),out)
            return tuple(values)

        sequence=action_sequence if action_sequence is not None else arena_sequence
        if sequence is not None:
            sequence_priority=70 if action_sequence is not None else 100
            return merged(sequence,sequence_priority),True
        if self.drive.new_driving and self.inside(t) and self.policy(t,claim)[1]:
            items=[(p,fn(t-start)) for start,duration,fn,p,name in self.effects
                   if start<=t<start+duration and name.startswith(WEAPON)]
            if self.fire:items.append((84,self.harpoon_fire_levels(t)))
            if not items:return merged(ZERO),True
            priority=max(p for p,_ in items)
            return merged(tuple(max(v[i] for p,v in items if p==priority) for i in range(4)),priority),True
        h=self.adrenaline.heart
        if h:
            if self.special(t) or t-h['start']>=5:
                self.say('Adrenaline stopped',reason='special sequence' if self.special(t) else 'duration complete',age=t-h['start'])
                self.adrenaline.cancel()
            else:
                beat=heartbeat_levels(h,t)
                out=tuple(map(max,out,beat))
        if (self.platform.live or (self.platform.gripped and t-self.platform.grip_at<.80 and t-self.platform.end<.30)) and not any(x[3]>63 and x[0]<=t<x[0]+x[1] for x in self.effects):
            v=self.platform.pressure(t)
            return merged((v,v,out[2],out[3]),64),True
        if 0<=t-self.actions.seen<=.24:
            return merged(combine(out,self.interaction_values('zipline',max(0,t-self.actions.slide))),70),True
        return merged(out),bool(claim or self.approved_active)
    def mix(self,t,custom,claim):
        levels,owner=self._base_mix(t,custom,claim)
        if not self.stronger_final_blows or not self.native_enabled:return levels,owner
        # Accept one continuous game request near a confirmed finishing contact.
        # A neutral packet ends it. Never restart or extend a recorded envelope.
        snap=self.approved.stealth.snap_at if self.strangle_enabled else -1e9
        hit=max(x for x in (-1e9,self.final_at,self.actions.kick,self.arena.close,snap) if x<=t)
        if hit<=self.final_blocked or hit<0 or hit>t:return levels,owner
        if hit!=self.final_seen:
            self.final_seen=hit
            self.final_origin=None
        if (self.inside(t) or t<self.weapon_mute or
                (self.grand and not self.grand['closed']) or
                (self.arena.live(t) and self.arena.close<hit) or
                self.actions.stab>hit or (self.strangle_enabled and
                self.approved.stealth.phase in ('into','start') and not self.approved.stealth.closed)):
            self.final_blocked=hit
            return levels,owner
        stamp,l,r=self.native_last
        if self.final_origin is None and self.native_run and -.150001<=self.origin_at-hit<=.150001:
            self.final_origin=self.origin_at
            self.say('Native finishing contact paired',offset_ms=round(1000*(self.origin_at-hit)))
        if (self.final_origin!=self.origin_at or not self.native_run or
                not 0<=t-stamp<=.25 or not (l or r)):return levels,owner
        native=scale_native((0,0,round(l*100/65535),round(r*100/65535)),self.cfg['native_intensity'],False)
        return combine(levels,native),owner

    def _base_mix(self,t,custom,claim):
        car=self.inside(t)
        driving=self.drive.driving
        self.legacy.driving=car
        raw=self.drive.motor(t) if driving else ZERO
        if driving and not self.drive.new_driving and self.cfg['pressure']=='on':raw=self.surge.apply(t,self.drive,raw,self.say)
        road=self.legacy.custom_levels(raw) if driving else ZERO
        boost_road=road
        if driving:
            inputs=self.drive.input
            trace=(self.drive.gear, self.drive.braking, self.drive.rev_active is not None,
                   tuple(sorted(self.drive.pulses)), bool(road[0]), getattr(self.drive,"activity_source","none"))
            if trace!=self.last_trace:
                self.last_trace=trace
                self.say('Drive layers',gear=trace[0],braking=trace[1],burnout=trace[2],
                         pulses=trace[3],lt_active=trace[4],source=trace[5],road=road,
                         controls=inputs[:2] if inputs else None)
        if driving and self.drive.new_driving:
            d=self.drive.drive_texture
            turb_trace=(d.turbulence_enabled,d.turb_block,d.turb_gear,d.turb_decay_at is not None,d.turb_release_at is not None,d.coast_at is not None,d.sustained_since is not None,d.sustained_amount>0,d.sustained_release is not None)
            if turb_trace!=getattr(self,'last_turb_trace',None):
                self.last_turb_trace=turb_trace
                self.say('Turbulence state',enabled=turb_trace[0],downshift_block=turb_trace[1],gear=turb_trace[2],decay=turb_trace[3],release=turb_trace[4],coast=turb_trace[5],sustained_qualifying=turb_trace[6],sustained_active=turb_trace[7],sustained_release=turb_trace[8],raw_main=raw[2:])
            status=(d.boost_status,d.reverse_confirmed,d.effective_gear,d.rise_seconds,round(d.strong_fraction,3),d.first_fifth_seen)
            if status!=getattr(self,'last_adaptive_trace',None):
                self.last_adaptive_trace=status
                self.say('Adaptive driving state',boost=status[0],reverse_confirmed=status[1],effective_gear=status[2],rise_seconds=status[3],factor=round(d.factor,3),strong_fraction=status[4],fifth_peak_used=status[5],raw_road=raw)
        if driving and (self.last_gear!=self.drive.gear or t-self.last_report>.5):
            self.last_report=t;self.last_gear=self.drive.gear
            self.say('Driving output',gear=self.drive.gear,levels=road,source=getattr(self.drive,'activity_source','none'),stage=self.drive.drive_texture.stage if self.drive.new_driving else 'legacy')
        warning=ZERO
        if self.cfg['telegraph_intensity']!='off' and not car:
            # HUD refreshes must not fill authored gaps or mask a counter.
            if not claim and not self.special(t) and not getattr(self,'stealth_output',False):
                warning=self.tele.motor(t,ZERO)
        active=[x for x in self.effects if x[0]<=t<x[0]+x[1]]
        if self.approved_active and self.approved_names:
            active.append((t,.001,None,self.approved_priority,self.approved_owner))
        top=max(active,key=lambda x:x[3])[4] if active else ''
        self.interaction25=bool(getattr(self,'trial25',False) or top.startswith(('Door ','Jimmy Bar')))
        kind=('counter' if top in COUNTERS and not self.special(t) else 'vehicle' if car else
              'combat' if self.special(t) or getattr(self,'stealth_output',False) or top.startswith(COMBAT+SHOT) else 'movement')
        # Split the active build-up only. Closing pulses keep both main channels.
        if self.actions.combat(t) is not None:
            lt,rt,l,r=custom
            custom=self.project(tuple(custom),'combat')
            if self.output_mode()=='adapt' and self.cfg['combat_triggers']=='on':
                custom=(0,0,max(l,lt),max(r,rt))
        elif self.arena.sample(t) is not None:
            custom=self.project(tuple(custom),'combat')
            if self.output_mode()=='adapt' and self.cfg['combat_triggers']=='on':
                custom=(0,0,custom[2],max(custom[3],self.arena.sample(t)[1]))
        elif (self.output_mode()=='adapt' and (self.grand or self.procedural) and not (self.grand or self.procedural)['closed']
                and self.special(t)):
            lt,rt,l,r=custom
            pressure=round(.65*max(lt,rt)) if self.cfg['combat_triggers']=='on' else 0
            custom=(0,0,max(l,r),pressure)
        else:
            custom=self.project(tuple(custom),kind)
        dt=max(0,min(.05,t-self.mix_time))
        self.mix_time=t
        locked,weapon,side,shot=self.policy(t,claim)
        if driving and self.cfg['road']=='refined' and not self.drive.new_driving:
            limit=8
            for key in ('boost','collision'):
                if key in self.drive.pulses:
                    start,seq=self.drive.pulses[key]
                    impact=segment(seq,t-start)
                    if impact:limit=max(limit,self.legacy.custom_levels(impact)[2])
            road=(*road[:2],min(road[2],limit),road[3])
        if driving:self.previous_road=road
        elif self.position=='sniper':road=self.previous_road
        focus=car and (weapon or self.side_hold or self.position=='sniper' or t<self.focus_until
                       or t<self.aim_until)
        if focus!=self.focused:
            self.focused=focus
            self.say('Driving fade',muted=focus,side=side,weapon=weapon,position=self.position)
        self.envelope=max(0.,self.envelope-dt/.20) if focus else min(1.,self.envelope+dt/.10)
        road=tuple(round(v*smooth(self.envelope)) for v in road)
        if driving and self.drive.new_driving and focus:
            # Weapon ownership immediately removes background road mains (including
            # coasting transfer), not the weapon's own output or native channel.
            road=(*road[:2],0,0)
            self.drive.drive_texture.clear_turbulence();self.drive.drive_texture.clear_sustained();self.drive.burnout_release.clear()
        # Active weapon effects own every ordinary custom vehicle channel, even
        # during their silent gaps. Only classified impacts may pass through.
        weapon_exclusive=bool(car and self.drive.new_driving and weapon)
        if weapon_exclusive:
            road=self.legacy.custom_levels(self.drive.protected_impacts) if driving else ZERO
            self.envelope=0.
            self.drive.drive_texture.clear_aux()
        if self.cfg['vehicle_triggers']=='off':
            road=(0,0,*road[2:]);boost_road=(0,0,*boost_road[2:])
        if self.drive.live_mode:
            road=tuple(min(100,round(v*self.drive.trigger_gain)) for v in road[:2])+tuple(road[2:])
            boost_road=tuple(min(100,round(v*self.drive.trigger_gain)) for v in boost_road[:2])+tuple(boost_road[2:])
        # Duck road texture only. Keep the independent collision layer.
        age=t-self.last.get('board_hit',-1e9)
        if driving and 0<=age<.30 and not weapon_exclusive:
            gain=1-smooth(min(1.,age/.035)) if age<.23 else smooth((age-.23)/.07)
            impacts=self.legacy.custom_levels(self.drive.protected_impacts) if self.drive.new_driving else ZERO
            if self.cfg['vehicle_triggers']=='off':impacts=(0,0,*impacts[2:])
            road=tuple(max(round(x*gain),min(x,y)) for x,y in zip(road,impacts))
        if driving and any(self.drive.ram_levels):
            hit=self.drive.ram_levels
            if self.cfg['vehicle_triggers']=='off':hit=(0,0,*hit[2:])
            road=combine(road,hit)
        self.road_triggers=road[:2]
        road=self.project(road,'road')
        warning=self.project(warning,'telegraph')

        # Confirmed boost owns its designated channels for the 800ms hold + 600ms
        # recovery. Four-channel devices receive trigger takeover; two-channel
        # adaptation maps that trigger behaviour onto the main motors. Airborne
        # boosts suppress the trigger portion and retain only the authored main pulse.
        tx=self.drive.drive_texture
        boost_live=bool(driving and self.drive.traversal and tx.boost_at is not None)
        if boost_live:
            if tx.boost_status=='airborne_main_only':
                boost_pulse=self.drive.pulses.get('boost')
                sampled=None
                if boost_pulse:
                    boost_start,boost_seq=boost_pulse
                    sampled=segment(boost_seq,t-boost_start)
                if sampled:
                    boost_event=self.legacy.custom_levels(sampled)
                    # Once grounded, preserve the current road and landing underneath
                    # an airborne-started boost, including its silent tail.
                    custom=combine(custom if claim else combine(custom,road),(0,0,*boost_event[2:]))
                    claim=True
            elif tx.boost_status in ('steady','recovering'):
                boost_event=(0,0,0,0)
                boost_pulse=self.drive.pulses.get('boost')
                if boost_pulse:
                    boost_start,boost_seq=boost_pulse
                    sampled=segment(boost_seq,t-boost_start)
                    if sampled:boost_event=self.legacy.custom_levels(sampled)
                if self.output_mode()=='adapt':
                    trigger_projection=self.project((boost_road[0],boost_road[1],0,0),'road') if self.cfg['vehicle_triggers']=='on' else ZERO
                    custom=(0,0,max(trigger_projection[2],boost_event[2]),max(trigger_projection[3],boost_event[3]))
                else:
                    trigger_pair=boost_road[:2] if self.cfg['vehicle_triggers']=='on' else custom[:2]
                    custom=(trigger_pair[0],trigger_pair[1],max(custom[2],boost_event[2]),max(custom[3],boost_event[3]))
                claim=True

            if any(self.drive.protected_impacts):
                hit=self.legacy.custom_levels(self.drive.protected_impacts)
                if self.cfg['vehicle_triggers']=='off':hit=(0,0,*hit[2:])
                custom=combine(custom,self.project(hit,'road'))

        if t<self.weapon_mute and self.native_run:self.native_eligible=False
        stamp,l,r=self.native_last
        self.last_mix_claim=locked
        if (locked or weapon_exclusive) and self.native_run:self.native_eligible=False
        if self.native_special(t):
            self.blast_end=self.blast_at=self.rise_at=-1e9
            return (custom if self.cfg['impulses'] in ('all','vehicle' if car else 'foot')
                    else (0,0,*custom[2:])),'protected sequence'
        blast=t<self.blast_end
        shift_window=bool(driving and self.drive.new_driving and 'gear' in self.drive.pulses and segment(self.drive.pulses['gear'][1],t-self.drive.pulses['gear'][0]) is not None)
        if shift_window and self.native_run:self.native_eligible=False
        allowed=self.native_enabled and t-stamp<=.25 and (((weapon_exclusive or shift_window) and blast) or (not weapon_exclusive and not shift_window and t>=self.weapon_mute and (blast or shot or (self.native_eligible and not locked))))
        native=scale_native((0,0,round(l*100/65535),round(r*100/65535)),self.cfg['native_intensity'],car) if allowed else ZERO
        if locked or weapon_exclusive or any(custom[:2]):warning=ZERO
        if any(warning) and not blast:
            return combine(combine(warning,custom),native),'counter telegraph'
        if car and self.repair_start is not None and not self.fire and not self.side_hold and not self.effects:
            custom=tuple(round(v*smooth(self.envelope)) for v in custom)
        base=combine(custom,road) if (0<=age<.30 and driving and (not locked or top.startswith('Seated reaction')) and not weapon_exclusive) or not claim or focus or self.envelope<1 else custom
        out=list(combine(combine(base,native),warning))
        route=(self.output_mode()=="normal" and self.cfg["vehicle_triggers"]=="on" and side and self.cfg['redirect']=='on' 
               and self.cfg['impulses'] in ('all','vehicle') and self.native_enabled and not weapon_exclusive and not shift_window)
        for i in range(2):
            value=native[i+2]
            if not route or base[i] or not custom[i+2]:
                self.routed[i]=0.
            else:
                target=min(20,value*.30) if value<custom[i+2] else 0
                self.routed[i]+=(target-self.routed[i])*min(1,dt/(.020 if target>self.routed[i] else .05))
                out[i]=round(self.routed[i])
        out=tuple(out)
        if self.output_mode()=="normal" and self.cfg[kind+"_triggers" if kind!="counter" else "combat_triggers"]=="on" and not claim and not focus and not any(base[:2]):
            out=self.legacy.peak_accent(out,native,(True,True))
        owner=('counter telegraph' if any(warning) else 'blast max' if blast and any(native) else 'side redirect' if any(self.routed)
               else 'weapon fade' if focus else 'custom' if claim else 'vehicle mix' if driving
               else 'native fresh' if allowed else 'native disqualified/waiting')
        if self.cfg['impulses'] not in ('all','vehicle' if car else 'foot'):out=(0,0,*out[2:])
        if driving and self.drive.new_driving and self.drive.drive_texture.boost_at is not None:
            status=(self.drive.drive_texture.boost_status,out[:2],owner)
            if status!=getattr(self,'last_boost_output',None):
                self.last_boost_output=status
                self.say('Boost trigger output',state=status[0],levels=status[1],owner=owner,raw=raw[:2],road=road[:2])
        else:self.last_boost_output=None
        return out,owner
