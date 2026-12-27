from __future__ import annotations
import json, math, os, queue, threading, time, traceback, re
from collections import deque
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / 'ArbiterRuntime'
import sys
sys.path.insert(0, str(RUNTIME))
from output_route import choose, GuardedOutput
from minput import project as minput_project

# Motor order is MInput's native order: LT, RT, left main, right main.
ZERO4 = (0, 0, 0, 0)

AGENT = r'''
'use strict';
let target=null, callback=null, original=null, installed=false, lastKey='', lastSend=0, guiHook=null, beat=0;
function install(){
 const game=Process.getModuleByName('MadMax.exe'), base=game.base;
 if(game.size!==98074624) throw new Error('Unexpected MadMax.exe image size; refusing to hook this build.');
 const call=base.add(0x28d41a7), thunk=base.add(0x2fb4e40), iat=base.add(0x32c33a8);
 if(call.readU8()!==0xe8 || !call.add(5).add(call.add(1).readS32()).equals(thunk)) throw new Error('XInput caller fingerprint mismatch.');
 if(thunk.readU8()!==0xff || thunk.add(1).readU8()!==0x25 || !thunk.add(6).add(thunk.add(2).readS32()).equals(iat)) throw new Error('XInput thunk fingerprint mismatch.');
 target=iat.readPointer(); let moduleName=null;
 for(const m of Process.enumerateModules()){
   if(!/^xinput.*\.dll$/i.test(m.name)) continue;
   const f=m.findExportByName('XInputSetState');
   if(f && f.equals(target)){moduleName=m.name;break;}
 }
 if(!moduleName) throw new Error('The game XInput target is not a verified XInputSetState export.');
 const range=Process.findRangeByAddress(target);
 if(!range || !range.protection.includes('x')) throw new Error('XInput target is not executable.');
 original=new NativeFunction(target,'uint32',['uint32','pointer']);
 callback=new NativeCallback(function(index, report){
   if(index!==0 || Date.now()-beat>1800) return original(index,report);
   if(report.isNull()) return 0;
   try{
     const left=report.readU16(), right=report.add(2).readU16();
     const key=left+':'+right, t=Date.now();
     // Keep changed values and a slow refresh; avoid a per-frame IPC flood.
     if(key!==lastKey || t-lastSend>=70){
       send({type:'native_request',left,right,ms:t,caller:this && this.returnAddress ? this.returnAddress.toString() : null});
       lastKey=key;lastSend=t;
     }
     return 0; // All slot-0 native requests are captured, never passed to hardware while the lease is live.
   }catch(e){send({type:'hook_warning',error:String(e)});return 0;}
 },'uint32',['uint32','pointer']);
 beat=Date.now(); Interceptor.replace(target,callback); Interceptor.flush(); installed=true;
 // Optional direct shield signal, recovered verbatim from the proven field-test route.
 try {
   const records=[[24826032,34233904,2187915155],[24827216,34375936,1373660434],[24832464,34316352,540689712],[24832496,34316672,1363318136],[24832560,34317072,3283330119],[24833072,34318992,4135795653],[24834768,34398208,2514015840],[24834800,34398384,837394743],[24834864,34398784,3064153057],[24837200,34328112,2168946225],[24837776,34492544,2708909699],[24850288,34855136,2094846113],[24850576,34855776,1727986622],[24850608,34856032,3767900875],[24850864,34873008,1029734043],[24850960,34874160,2654724412],[24851248,34875120,3564408478],[24851472,34876960,1110311220],[24851504,34877216,2992315636],[24851600,34857648,2975003610],[24851664,34858304,3402047676],[24851728,34859200,3439248686],[24852112,34861984,2218793350],[24852144,34862176,3306956793],[24852208,34862560,2802896270],[24852272,34862992,819593979],[24852464,34857856,4021857912],[24852720,34866256,1709646031],[24854544,34855552,137207966],[24854672,34879920,3056528875],[24855056,34880768,1576716551],[24855600,34884480,3447785662],[24857936,35110304,16342092],[24858032,34746112,1870138567],[24926464,37742736,1507682738],[24838576,34232608,2632710288]];
   for(const [r,c,h] of records){const p=base.add(r);if(!p.readPointer().equals(base.add(c))||p.add(8).readU32()!==h)throw Error('GUI binding mismatch');}
   const p=base.add(0x20d1f20),range=Process.findRangeByAddress(p);
   if(!range||!range.protection.includes('x'))throw Error('GUI route not executable');
   guiHook=Interceptor.attach(p,{onEnter(a){
     if(Date.now()-beat>1800||!this.returnAddress.equals(base.add(0x2fb754f)))return;
     try{const q=a[2],tag=q.readU32(),n=tag&65535;if((tag>>>16)!==4||n<1||n>160||q.add(4).readU32()!==0)return;
       const name=q.add(8).readPointer().readUtf8String(n);if(name==='gui_ogc_effects_shatter'||name==='gui_weapon_changed'||/wall[_. ]?(finisher|kill|strike)/i.test(name))send({type:'direct_gui',name,ms:Date.now()});
       if(/canteen|cantine|heal|drink|water/i.test(name)){
         function typed(p){try{const tag=p.readU32();if(p.add(4).readU32()!==0)return null;if(tag===0x30000){let v=p.add(8).readFloat();return Number.isFinite(v)?{tag,value:v}:null;}if(tag===0x10000){let v=p.add(8).readU32();return v<=1?{tag,value:v}:null;}return {tag,raw_u32:p.add(8).readU32()};}catch(_){return null;}}
         send({type:'canteen_shadow',name,route:'direct_gui',raw_slots:[typed(a[3]),typed(a[4])],ms:Date.now()});
       }
     }catch(e){}
   }});
   send({type:'direct_gui_ready'});
 }catch(e){send({type:'hook_warning',error:'Shield GUI route: '+String(e)});}

 return {status:'native_suppression_installed',module:moduleName,target:target.toString(),game_size:game.size};
}
function finish(){
 if(guiHook){guiHook.detach();guiHook=null;}
 if(installed && target){Interceptor.revert(target);Interceptor.flush();installed=false;}
 return {status:'native_suppression_removed'};
}
rpc.exports={install,finish,heartbeat(){beat=Date.now();return installed;}};
'''


def clamp(v, lo=0, hi=100):
    return max(lo, min(hi, int(round(v))))


def jolt_decay(levels, hold=0.065, decay=0.5, curve=1.15):
    levels = tuple(levels)
    duration = hold + decay
    def sample(t):
        if t < hold:
            return levels
        if decay <= 0:
            return ZERO4
        p = min(1.0, max(0.0, (t-hold)/decay))
        gain = (1.0-p) ** curve
        return tuple(clamp(v*gain) for v in levels)
    return duration, sample


class NativeSuppressor:
    def __init__(self, callback):
        import frida
        self.frida=frida;self.callback=callback;self.session=None;self.script=None
    def start(self):
        device=self.frida.get_local_device()
        procs=device.enumerate_processes()
        proc=next((p for p in procs if p.name.lower()=='madmax.exe'),None)
        if not proc:raise RuntimeError('MadMax.exe is not running. Start the game first.')
        self.session=device.attach(proc.pid)
        self.script=self.session.create_script(AGENT)
        self.script.on('message',self._on_message)
        self.script.load()
        result=self.script.exports_sync.install()
        return proc.pid,result
    def _on_message(self,message,data):
        if message.get('type')=='send':
            payload=message.get('payload') or {}
            self.callback(payload)
        elif message.get('type')=='error':
            self.callback({'type':'hook_error','error':message.get('stack') or message.get('description')})
    def stop(self):
        try:
            if self.script:
                try:self.script.exports_sync.finish()
                except Exception:pass
                self.script.unload()
        finally:
            if self.session:
                try:self.session.detach()
                except Exception:pass



# This branch embeds the recovered Observer 11; there is no timeline tailer.
sys.path.insert(0,str(ROOT/'MaxObserver'))
from Observer import Capture
from minput import XInputRoute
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
            self.capture.send('frame',**self.pending_frame,wrote=updated!=last_write,held=self.last_output or ZERO4)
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
    def stop(self):self.stop_event.set()
    def heartbeat_loop(self):
        # RPC can block behind animation-agent work. Never block the motor scheduler on it.
        while not self.stop_event.is_set():
            if self.guard and self.guard.fault:return
            try:
                if not self.suppress.script.exports_sync.heartbeat():
                    raise RuntimeError('Native suppression no longer installed')
                self.beat_ack=time.monotonic()
            except Exception as e:
                self.beat_error=str(e);return
            if self.stop_event.wait(.20):return
    def run(self):
        last_beat=last_write=last_refresh=last_input=last_status=0.;last_drops=0
        try:
            results=None
            self.lab=Lab()
            # The action detectors own crate stomp and strangle output.
            # Keep Lab's unrelated Shiv/vehicle-headslam observations, but prevent duplicate legacy output.
            self.lab.crate_enabled=False
            self.lab.stealth.enabled=False
            self.lab.food.offsets=self.engine.food_offsets.copy()
            self.lab.food.plan=self.engine.food_plan
            self.lab.food_enabled=self.engine.food_enabled
            self.lab.reload_enabled=self.engine.reload_enabled
            if self.diagnostics:
                results=settings_panel.LEGACY.parent/'Results'
                results.mkdir(parents=True,exist_ok=True)
                path=results/(time.strftime('Arbiter25_%Y%m%d_%H%M%S')+'_'+str(time.time_ns()%1000000)+'.jsonl')
                self.file=path.open('w',encoding='utf-8',buffering=1)
                self.log('Recording '+str(path))
            self.ui_send('status','Opening controller…')
            if getattr(self,'experimental',None):
                from experimental_output import open_route
                self.route=open_route(self.experimental)
                # The separate opt-in hardware profile owns its channel count.
                # Do not change the stored Xbox settings.
                self.engine.cfg['output']='normal'
            else:
                self.route,_=choose(self.engine.cfg['backend'])
            self.engine.hardware_channels=self.route.channels
            self.ui_send("info",str(getattr(self.route,"minput_identity",self.route.name)))
            self.ui_send('controller',(self.route.name,self.route.channels,self.engine.output_mode()))
            self.log('Arbiter 2.5.5 output route',channels=self.route.channels,
                     connection=getattr(getattr(self.route,'active',self.route),'connection','unknown'),route=self.route.name)
            self.route.write(ZERO4) # Keep motors neutral during potentially slow setup.
            try:self.pad=XInputRoute(required_slot=0,probe_only=True);self.log('Read-only B / LT / A input available (XInput slot 0)')
            except Exception as e:self.log('B proxy unavailable: '+str(e))
            # Finish animation-agent initialization before installing the native
            # suppression lease. No motor effects or watchdog during this stage.
            self.ui_send('status','Initializing embedded animation reader…')
            self.log('Starting animation reader before native suppression')
            self.observer=Capture(feed=self.feed)
            self.observer.results=results
            self.reader_thread=threading.Thread(target=self.observer.run,name='Embedded animation reader',daemon=True)
            self.reader_thread.start()
            deadline=time.monotonic()+60.
            while not self.observer.startup_ready.wait(.05):
                if self.stop_event.is_set():return
                if self.observer.done.is_set():raise RuntimeError('Embedded reader stopped during initialization')
                for _ in range(100):
                    try:k,v=self.observer.ui.get_nowait()
                    except queue.Empty:break
                    if k=='error':raise RuntimeError('Embedded reader: '+str(v))
                    if k=='status':self.ui_send('status',str(v)+' | Initializing')
                if time.monotonic()>deadline:raise RuntimeError('Embedded reader startup timed out')
            if self.stop_event.is_set():return
            if not self.observer.audio_ready.is_set():raise RuntimeError('Audio readiness gate failed')
            self.log('Animation reader and FMOD playback hooks verified',audio=self.observer.audio_status)
            self.ui_send('status','Installing native suppression…')
            self.suppress=NativeSuppressor(self.put)
            pid,details=self.suppress.start()
            self.ui_send('info',f'MadMax.exe attached (PID {pid})')
            self.log('Native suppression installed',pid=pid,details=details)
            self.beat_thread=threading.Thread(target=self.heartbeat_loop,name='Native hook heartbeat',daemon=True)
            self.beat_thread.start()
            deadline=time.monotonic()+8.
            while not self.beat_ack:
                if self.stop_event.wait(.025):return
                if self.beat_error:raise RuntimeError('Native hook heartbeat during startup: '+self.beat_error)
                if self.observer.done.is_set():raise RuntimeError('Embedded reader stopped during initialization')
                if time.monotonic()>deadline:raise RuntimeError('No initial native heartbeat acknowledgement')
            if self.stop_event.is_set():return
            if self.beat_error or time.monotonic()-self.beat_ack>.9:
                raise RuntimeError('Initial native heartbeat is no longer current')
            self.log('Initial native heartbeat acknowledged')
            # Discard gameplay events captured before the test became active, but
            # retain hook status/error messages for the normal drain.
            pending=[]
            for _ in range(min(self.events.qsize(),16384)):
                try:stamp,row=self.events.get_nowait()
                except queue.Empty:break
                if row.get('type') in ('direct_gui_ready','hook_error','hook_warning'):
                    pending.append((stamp,row))
            for item in pending:
                try:self.events.put_nowait(item)
                except queue.Full:self.drops+=1
            self.ui_send('status','Arbiter 2.5.5 active · native '+('enabled with per-motor maximum' if self.engine.native_enabled else 'disabled'))
            self.log('Setup complete; arming output watchdog',native_enabled=self.engine.native_enabled)
            self.guard=GuardedOutput(self.route);self.guard.write(ZERO4)
            self.armed_at=time.monotonic()
            self.log('Integration settings',values=self.engine.cfg)
            self.engine.set_basic(self.basic_pref)
            if self.capture_profile is not None:
                from capture_stream import Recorder,folder
                self.drink_key=os.getenv('HFMDK_DRINK_BUTTON','dpad_up').lower()
                self.capture=Recorder(folder(),self.capture_profile,self.engine.hardware_channels,
                    self.engine.output_mode(),self.armed_at,lambda msg:self.ui_send('capture',msg))
                self.ui_send('capture','Recording '+self.capture.path.name)
            while not self.stop_event.is_set():
                now=time.monotonic()
                # Actual acknowledged hook heartbeat; fail closed before the native hook falls open.
                if self.beat_error:raise RuntimeError('Native hook heartbeat: '+self.beat_error)
                if now-self.beat_ack>.9:raise RuntimeError('Native hook heartbeat stalled')
                if self.guard.fault:raise RuntimeError(self.guard.fault)
                for _ in range(100):
                    try:k,v=self.observer.ui.get_nowait()
                    except queue.Empty:break
                    if k=='error':raise RuntimeError('Embedded reader: '+str(v))
                    if k=='status' and self.diagnostics:self.ui_send('status',str(v)+' | Arbiter 2.5.5')
                if self.observer.done.is_set():raise RuntimeError('Embedded reader stopped')
                self.drain();now=time.monotonic()
                if self.capture:self.capture.send('tick',t=now)
                self.engine.tick(now)
                if self.pad and now-last_input>=.025:
                    last_input=now
                    try:
                        s=self.pad.read()
                        self.accept_pad(s,now)
                    except Exception as e:
                        if self.capture:self.capture.send('pad_error',t=now)
                        self.log('B input unavailable: '+str(e));self.pad.closed=True;self.pad=None;self.engine.b_down=None;self.engine.side_hold=False;self.engine.drink_input(None,now)
                last_write=self.capture_frame(now,last_write)
                if now-last_refresh>=.025:self.guard.refresh();last_refresh=now
                if self.drops!=last_drops:self.record('queue_drop',total=self.drops);last_drops=self.drops
                time.sleep(.008)
        except Exception as e:self.error=str(e);self.log('ERROR: '+self.error,traceback=traceback.format_exc());self.ui_send('status','ERROR: '+self.error)
        finally:
            self.stop_event.set()
            if self.observer:self.observer.stop.set()
            try:
                if self.guard:self.guard.close()
                elif self.route:self.route.close()
            except Exception as e:self.log('Controller shutdown: '+str(e))
            if self.beat_thread:self.beat_thread.join(timeout=1.0)
            try:
                if self.suppress:self.suppress.stop()
            except Exception as e:self.log('Native restoration warning: '+str(e))
            if self.capture:
                observer=self.observer
                self.capture.send('health',host_lost=getattr(observer,'lost',0),
                    audio_lost=getattr(observer,'capture_audio_lost',0),
                    agent_lost=getattr(observer,'capture_counts',{}).get('agent_queue_drops',0),
                    stale_vehicle=self.stale_drive)
                path=self.capture.close(self.drops,self.error)
                self.ui_send('capture',('Saved '+path.name if not self.capture.lost and not self.drops and not self.error else 'Check recording: '+path.name) if path else 'Capture failed: '+str(self.capture.error))
                if path:
                    self.ui_send('capture','Verifying offline · '+path.name)
                    try:
                        from Replay import report as verify_report
                        verdict=verify_report(path)
                        self.ui_send('capture',verdict['result']+' · '+path.name)
                    except Exception as exc:
                        self.ui_send('capture','Verification failed · '+str(exc))
                        try:path.with_suffix('.failure.txt').write_text(str(exc),encoding='utf8')
                        except OSError:pass
            if self.pad:self.pad.closed=True # input-only, never write through XInput
            if self.reader_thread:
                self.log('Saving embedded reader results')
                self.reader_thread.join(timeout=30)
                if self.reader_thread.is_alive():self.log('Reader still finalizing; uncompressed capture remains in Results')
            try:
                if self.lab.trace:
                    report=self.lab.save(settings_panel.LEGACY.parent/'Results',self.drops)
                    if not self.diagnostics:report.replace(report.with_name('Arbiter25-Latest.zip'))
            except Exception as exc:self.error='Arbiter report save failed '+str(exc)
            self.record('finished',queue_drops=self.drops)
            if self.file:self.file.close();self.file=None
            self.ui_send('status',('Error: '+self.error) if self.error else 'Stopped. Game rumble restored.'+(' Diagnostics in Results.' if results else ''))
            self.ui.put(('finished',''))

from desktop import App
if __name__=='__main__':
    from launcher import enter
    enter(App,Runtime)
