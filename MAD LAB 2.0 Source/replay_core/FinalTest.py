from __future__ import annotations
import json, math, os, queue, threading, time, traceback, re
from collections import deque
from pathlib import Path
ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / 'ArbiterRuntime'
import sys
sys.path.insert(0, str(RUNTIME))
from minput import project as minput_project
ZERO4 = (0, 0, 0, 0)
sys.path.insert(0,str(ROOT/'MaxObserver'))
from design import JUMP_FP
from grand_design import PAIR, family
from integration import Engine
import settings_panel
from calculated import Lab
FIELD=re.compile(r'wall|midhigh_combo|slam|thunder|explos|explod|deton|blast|harpoon|boomstick',re.I)
CONTACT=re.compile(r'impact|bodyfall|takehit|givehit|crash|debris|concrete|bodyhit|weapon_hit',re.I)

class Runtime(threading.Thread):
    def __init__(self,ui,native_enabled=False,evade_mode='on'):
        super().__init__(daemon=True);self.ui=ui;self.stop_event=threading.Event();self.events=queue.Queue(16384);self.drops=0;self.observer=None;self.reader_thread=None;self.suppress=None;self.guard=None;self.route=None;self.pad=None;self.file=None;self.start_at=time.monotonic();self.last_output=None;self.engine=Engine(self.log);self.direct_gui=False;self.beat_thread=None;self.beat_ack=0.;self.beat_error=None;self.error=None;self.armed_at=float("inf");self.engine.native_enabled=bool(native_enabled);self.engine.evade_mode=evade_mode;self.last_owner=None;self.last_approved_trace=None;self.shadow_seen={};self.shadow_second=-1;self.shadow_count=0;self.wall_inputs=deque(maxlen=80);self.wall_input_prev=None;self.wall_input_active=False;self.test_labels=queue.Queue(128)
        self.diagnostics=False
        self.capture=None
        self.capture_profile=None
        self.stale_drive=0
        self.drink_key=None
        self.basic_pref=True
        self.trace_until=-1e9
        self.trace_clips={}
        self.native_start=None
        self.native_peak=[0,0]
    def record(self,typ,**kw):
        if self.file:self.file.write(json.dumps({'type':typ,'ms':round((time.monotonic()-self.start_at)*1000),'utc_ms':round(time.time()*1000),**kw},default=str,separators=(',',':'))+'\n')
    def ui_send(self,k,v):
        if k=='log' and self.ui.qsize()>1000:return
        try:self.ui.put_nowait((k,v))
        except queue.Full:pass
    def log(self,msg,**kw):
        if self.diagnostics:
            self.record('decision',message=msg,**kw)
            self.ui_send('log',time.strftime('%H:%M:%S')+' '+msg)
        elif msg.startswith(('ERROR','Controller shutdown','Native restoration','B proxy','B input')):self.ui_send('info',msg)
    def put(self,row):
        try:self.events.put_nowait((time.monotonic(),row))
        except queue.Full:self.drops+=1
    def feed(self,row):
        typ=row.get('type')
        if typ in ('audio_playback','field_audio','field_clip'):
            self.put(row);return
        if typ=='animation_playback':
            paths=row.get('clip_paths') or []
            if not paths and row.get('clip_fingerprint') in JUMP_FP:self.put(row);return
            if not paths:return
            if any(FIELD.search(p) for p in paths) and not any('/mmax/' in p.lower() or '/chumbucket/' in p.lower() or p.lower().replace(chr(92),'/') in PAIR for p in paths):
                self.put(dict(row,type='field_clip'))
                return
            if not any('/mmax/' in p.lower() or '/chumbucket/' in p.lower() or 'genr_fby_gr_jump_short_fwd' in p.lower() or p.lower().replace('\\','/') in PAIR for p in paths):return
        elif typ=='wrestle_alternate_slots':self.put(row);return
        elif typ=='event_registration':
            if not re.search(r'canteen|cantine|heal|drink|water|wall',str(row.get('details',{}).get('event_name','')),re.I):return
        elif typ not in ('game_event','combat_move','graph_output','boarding_action','player_vehicle_candidate','vehicle_telemetry','weapon_signal_candidate','weapon_selection_candidate','canteen_shadow','parry_progress','unblockable_icon'):return
        self.put(row)
    def observe(self,row,t):
        typ=row['type']
        name=str(row.get('name',''))
        paths=row.get('clip_paths') or []
        if typ in ('animation_playback','field_clip'):
            if not any(FIELD.search(p) for p in paths):return
            self.trace_until=t+3
            key=(str(row.get('control')),tuple(paths))
            prev=self.trace_clips.get(key)
            c=row.get('clock_s') or 0.
            if prev and t-prev[0]<.040 and c>=prev[1]-.08:return
            if len(self.trace_clips)>512:self.trace_clips.clear()
            self.trace_clips[key]=(t,c)
        elif typ in ('audio_playback','field_audio'):
            if FIELD.search(name):self.trace_until=t+3
            elif not (t<=self.trace_until and CONTACT.search(name)):return
        elif typ=='combat_move' and str(row.get('id')) in ('23','24'):
            self.trace_until=t+3
        elif FIELD.search(name) or (typ in ('weapon_signal_candidate','weapon_selection_candidate') and FIELD.search(str(row.get('details','')))):
            self.trace_until=t+3
        elif t>self.trace_until or typ not in ('combat_move','game_event','graph_output'):return
        elif name=='act_navigate':return
        q=self.engine.grand or {}
        self.record('field_observation',event=row,source_ms=round((t-self.start_at)*1000),
                    family=q.get('family'),player_clip=q.get('path'),clock=q.get('clock'),
                    closed=q.get('closed'),inside=self.engine.inside(t),mode=self.engine.weapon_mode,
                    basic=self.engine.basic_enabled,native_peak=self.native_peak if self.native_start is not None else None)

    def drain(self):
        while True:
            try:label=self.test_labels.get_nowait()
            except queue.Empty:break
            if self.capture:self.capture.send('marker',t=time.monotonic(),label=label)
            self.record('test_label',label=label)
            if self.observer:self.observer.manual_notes.put_nowait(('Test',label))
            self.ui_send('log','TEST LABEL: '+label)
        deadline=time.monotonic()+.012
        for _ in range(2048):
            if time.monotonic()>=deadline:break
            try:t,row=self.events.get_nowait()
            except queue.Empty:break
            typ=row.get('type');now=time.monotonic()
            # Do not replay stale motion data if a backlog develops.
            if (now-t>.50 or t<self.armed_at) and typ not in ('direct_gui_ready','hook_error','hook_warning'):
                self.drops+=1;continue
            if now-t>=.16 and (typ=='graph_output' and row.get('details',{}).get('vehicle_match')
                or row.get('name') in ('arbiter_vehicle_state','player_vehicle_speed','engine_start_candidate')):
                self.stale_drive+=1
                self.record('stale_drive_signal',age_ms=round(1000*(now-t)))
                continue
            wall=time.time()*1000
            if self.capture:self.capture.send('event',t=t,now=now,wall=wall,row=row)
            self.dispatch(row,t,now,wall)

    def dispatch(self,row,t,now,wall):
        typ=row.get('type')
        if typ=='basic_setting':
            self.engine.set_basic(row['enabled'])
            return
        if typ=='drink_input':
            self.engine.drink_input(row['down'],t)
            return
        if getattr(self,'lab',None):
            self.lab.observe(row,t,now,wall)
            if typ in ('audio_playback','field_audio') and self.lab.engine_audio==t:
                drive=self.engine.drive
                if drive.live_mode and drive.driving and drive.entry_at is not None and not drive.live.started:
                    drive.live.audio=t
        if typ!='native_request':self.observe(row,t)
        if typ=='canteen_shadow' or re.search('canteen|cantine|heal|drink|water',str(row.get('name','')),re.I):
            self.record('water_observation',event=row,held=self.engine.drink_down,
                        loop=bool(self.engine.interaction and self.engine.interaction['fam']=='drink'))
        if typ in ('field_audio','field_clip'):return
        if typ=='audio_playback':
            age=wall-row['call_utc_ms'] if isinstance(row.get('call_utc_ms'),(int,float)) else None
            if age is not None and age<=500:self.engine.audio(row,t)
            elif 'evade' in str(row.get('name','')).lower() or 'drink' in str(row.get('name','')).lower():self.record('audio_stale',name=row.get('name'),age_ms=age)
        elif typ in ('wrestle_layer_shadow','wrestle_alternate_slots'):self.record(typ,event=row)
        elif typ=='animation_playback':
            if (row.get('source')=='group control clock' or any(family(str(p).lower()) for p in row.get('clip_paths',[])) or row.get('clip_fingerprint') in JUMP_FP or any(any(k in str(p).lower() for k in ('jump','fall_','land','repair','floored_stomp','fury_suplex','fury_piledriver','fury_fireman','fury_throw')) for p in row.get('clip_paths',[]))) and self.engine.debounce('trace:'+str(row.get('control'))+str(row.get('clip_paths')),t,.10):self.record('animation_trace',event=row,delay_ms=round((now-t)*1000))
            self.engine.anim(row,t)
        elif typ=='native_request':
            amps=[row.get('left',0),row.get('right',0)]
            if any(amps):
                if self.native_start is None:
                    self.native_start=t
                    self.native_peak=[0,0]
                    self.record('native_onset',call_utc_ms=row.get('ms'),motors=amps,mode=self.engine.weapon_mode,inside=self.engine.inside(t))
                self.native_peak=[max(a,b) for a,b in zip(self.native_peak,amps)]
            elif self.native_start is not None:
                self.record('native_end',call_utc_ms=row.get('ms'),duration_ms=round(1000*(t-self.native_start)),peak=self.native_peak)
                self.native_start=None
            self.record('native_request',left=row.get('left',0),right=row.get('right',0),call_utc_ms=row.get('ms'),caller=row.get('caller'),reservation=self.engine.reservation(t),active_clips=[v['path'] for v in self.engine.paths.values() if t-v['last']<.35],native_enabled=self.engine.native_enabled);self.engine.native(int(row.get('left',0)),int(row.get('right',0)),t,row.get('ms'))
            if isinstance(row.get('ms'),(int,float)):
                self.engine.native_last=(min(t,now-max(0.,(wall-row['ms'])/1000)),int(row.get('left',0)),int(row.get('right',0)))
        elif typ=='direct_gui_ready':self.direct_gui=True;self.log('Verified direct shield GUI hook attached')
        elif typ=='hook_error':raise RuntimeError(str(row.get('error')))
        elif typ=='hook_warning':self.log('Hook warning: '+str(row.get('error')))
        else:
            n=str(row.get('name','')).lower()
            if typ=='game_event' and self.direct_gui and n=='gui_ogc_effects_shatter':return
            if typ!='graph_output' or n!='act_navigate':self.record('signal',event=row,delay_ms=round((now-t)*1000))
            self.engine.event(row,t)
    def accept_pad(self,s,now):
        if self.capture:self.capture.send('pad',t=now,state=s)
        self.lab.pad(s,now)
        if s is None:self.engine.b_down=None;self.engine.side_hold=False;self.engine.drink_input(None,now)
        else:
            a=bool(s.get('buttons',{}).get('a'));lt=int(s.get('lt',0));lt_down=lt>=30 if not self.engine.lt_down else lt>=20
            if self.observer and (lt_down and not self.engine.lt_down or a and not self.engine.a_down):
                marker={'type':'movement_input','utc_ms':round(time.time()*1000),'lt':lt,'a':a,'lx':s.get('lx'),'ly':s.get('ly')}
                try:self.observer.movement_inputs.put_nowait(marker)
                except queue.Full:self.record('movement_marker_drop')
            self.engine.pad_sample(s,now)
            self.engine.repair_drive=int(s.get('rt',0))>=30 and self.engine.inside(now) and not lt_down
            buttons=s.get('buttons',{}); attack={k:bool(buttons.get(k)) for k in ('x','y','b','a','lb','rb')};attack['rt']=int(s.get('rt',0))>=30
            active=now-self.engine.wall_seen<2.5 or now<=self.trace_until
            if active or self.engine.drive.driving:
                self.record('field_input',buttons=buttons,lt=s.get('lt'),rt=s.get('rt'),lx=s.get('lx'),ly=s.get('ly'))
            if attack!=self.wall_input_prev:
                self.wall_inputs.append((now,attack.copy()));self.wall_input_prev=attack
                if active and self.wall_input_active:self.record('wall_attack_input',buttons=attack)
            if active and not self.wall_input_active:
                self.record('wall_attack_context',buttons=attack,recent=[{'ago_ms':round((now-ts)*1000),'buttons':v} for ts,v in self.wall_inputs if now-ts<=1.25])
            self.wall_input_active=active
            self.engine.button(bool(s.get('buttons',{}).get('b')),now,a,lt)
            held=bool(s.get('buttons',{}).get(self.drink_key or os.environ.get('HFMDK_DRINK_BUTTON','dpad_up').lower()))
            if held!=self.engine.drink_down:self.record('drink_input',down=held)
            self.engine.drink_input(held,now)

    def capture_frame(self,now,last_write):
        updated=self.write_frame(now,last_write)
        if self.capture:
            self.capture.send('frame',**self.pending_frame,**(self.capture.health(self) if hasattr(self.capture,'health') else {}),wrote=updated!=last_write,held=self.last_output or ZERO4)
        return updated

    def write_frame(self,now,last_write):
        custom,claim=self.engine.sample(now)
        lab=getattr(self,'lab',None)
        if lab:
            fx=lab.effects(now)  # Max-owned, locally armed Lab interactions; no global combat/vehicle veto.
            self.engine.stealth_output=bool(self.engine.approved_active and any(n.startswith('Stealth strangle') for n in self.engine.approved_names))
            # Stealth completion is already armed by Max-specific interaction signals.
            stealth=lab.stealth.sample(now,self.engine)
            self.engine.stealth_output=self.engine.stealth_output or any(stealth)
            fx=tuple(map(max,fx,stealth))
            self.engine.trial25=any(fx)
            if any(fx):
                custom=tuple(map(max,custom,fx))
                claim=True
        # Single writer; mix resolves per-channel eligibility before output.
        out,owner=self.engine.mix(now,custom,claim);out=minput_project(out,4,False)
        if lab:lab.frame(now,self.engine,out,fx)
        approved_candidates=[{'name':name,'priority':int(priority),'levels':tuple(levels)}
                             for priority,levels,name in getattr(self.engine,'approved_candidates',[])]
        approved_active=bool(getattr(self.engine,'approved_active',False))
        selected_approved=list(getattr(self.engine,'approved_names',[])) if approved_active else []
        approved_priority=getattr(self.engine,'approved_priority',-1)
        approved_base_priority=getattr(self.engine,'approved_base_priority',0)
        approved_trace=(tuple((x['name'],x['priority']) for x in approved_candidates),
                        tuple(selected_approved),int(approved_priority),approved_active,
                        int(approved_base_priority))
        has_approved_trace=bool(approved_candidates or selected_approved)
        had_approved_trace=bool(self.last_approved_trace and self.last_approved_trace[0])
        if has_approved_trace and approved_trace!=self.last_approved_trace:
            self.record('approved_action_resolution',candidates=approved_candidates,
                        selected=selected_approved,selected_priority=approved_priority,
                        existing_priority=approved_base_priority,
                        selected_by_existing_scheduler=approved_active)
            self.last_approved_trace=approved_trace
        elif had_approved_trace and not has_approved_trace:
            self.record('approved_action_resolution',candidates=[],selected=[],
                        selected_priority=-1,existing_priority=approved_base_priority,
                        selected_by_existing_scheduler=False)
            self.last_approved_trace=None
        active_effects=[name for start,duration,fn,priority,name in self.engine.effects if start<=now<start+duration]
        q=getattr(self.engine,'grand',None)
        grand_state=({k:q.get(k) for k in ('family','path','control','start','clock','dur','last','until','cue','hits','closed','last_audio','last_impact','master','stealth_rear')}
                     if isinstance(q,dict) else None)
        combat_open=bool(getattr(self.engine,'combat_open',False))
        try:combat_context=bool(self.engine._combat_context(now))
        except Exception:combat_context=False
        native_sample=getattr(self.engine,'native_last',None)
        if approved_active:
            active_effects.extend(n for n in selected_approved if n not in active_effects)
        if self.capture:
            self.pending_frame=dict(t=now,requested=out,custom=custom,claim=bool(claim),owner=owner,
                layer=fx if lab else ZERO4,position=self.engine.position,
                effects=active_effects,approved_candidates=approved_candidates,
                approved_selected=selected_approved,approved_priority=approved_priority,
                approved_active=approved_active,grand_state=grand_state,
                combat_open=combat_open,combat_context=combat_context,native_sample=native_sample)
        if self.diagnostics or lab and not lab.full:
            decision=(owner,tuple(active_effects),tuple(selected_approved),bool(lab and any(fx)),bool(any(out)),bool(claim))
            if lab and decision!=getattr(self,'last_decision',None) and (active_effects or getattr(self,'previous_effects',None)):
                lab.note(now,'effect_transition',active=active_effects,owner=owner,requested=out,
                    previous=self.previous_effects if hasattr(self,'previous_effects') else [],
                    family=(grand_state or {}).get('family'),protected=self.engine.native_special(now))
                self.previous_effects=active_effects
            if decision!=getattr(self,'last_decision',None):
                self.last_decision=decision
                if lab and (approved_candidates or selected_approved or any(fx)):
                    lab.note(now,'output_decision',owner=owner,selected=selected_approved,
                        candidates=approved_candidates,base_priority=approved_base_priority,
                        layer=fx,requested=out,protected=self.engine.native_special(now))
                self.record('output_decision',owner=owner,active=active_effects,selected=selected_approved,
                    candidates=approved_candidates,base_priority=approved_base_priority,
                    layer=fx if lab else ZERO4,custom=custom,requested=out,claim=bool(claim),
                    position=self.engine.position,protected=self.engine.native_special(now),
                    native_eligible=self.engine.native_eligible)
        if owner!=self.last_owner:
            self.record('arbitration',owner=owner,claim=claim,reservation=self.engine.reservation(now),custom=custom,native_enabled=self.engine.native_enabled,
                approved_candidates=approved_candidates,approved_selected=selected_approved,
                approved_priority=approved_priority,approved_active=approved_active,
                grand_state=grand_state,combat_open=combat_open,combat_context=combat_context,
                native_sample=native_sample,lab_layer=fx if lab else ZERO4);self.last_owner=owner
        if getattr(self,'experimental',None) and getattr(self.route,'driving',None) is not None:
            # Resistance can change while all four rumble values stay zero.
            if now-last_write<.008-1e-9:return last_write
            with self.guard.lock:
                if self.guard.fault:raise RuntimeError(self.guard.fault)
                self.route.live(self.engine,now,out)
                self.guard.last=out
                self.guard.refresh()
            if out!=self.last_output:
                self.record('output',motors=out,requested=out,custom=custom,owner=owner,
                    approved_candidates=approved_candidates,approved_selected=selected_approved,
                    approved_priority=approved_priority,approved_active=approved_active,
                    grand_state=grand_state,combat_open=combat_open,combat_context=combat_context,
                    native_sample=native_sample,lab_layer=fx if lab else ZERO4)
            self.last_output=out
            return now
        refresh_pads=(getattr(getattr(self,'route',None),'refresh_pads',False) is True
                      and any(out[:2]) and now-last_write>=.024)
        if (out!=self.last_output or refresh_pads) and (not any(out) or now-last_write>=.008-1e-9):
            accepted=self.guard.write(out)
            self.last_output=accepted
            last_write=now
            self.record('output',motors=accepted,requested=out,custom=custom,owner=owner,road_gain=round(self.engine.envelope,3),redirect=tuple(map(round,self.engine.routed)),
                active_effects=active_effects,approved_candidates=approved_candidates,
                approved_selected=selected_approved,approved_priority=approved_priority,
                approved_active=approved_active,grand_state=grand_state,
                combat_open=combat_open,combat_context=combat_context,native_sample=native_sample,
                lab_layer=fx if lab else ZERO4)
        elif any(out) and now-last_write>=.025:
            self.last_output=self.guard.write(out)
            last_write=now
        return last_write
