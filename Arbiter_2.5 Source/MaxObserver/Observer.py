"""HF-MDK Observer 10: Max/Chumbucket animation, gameplay-event and native-rumble readout."""
import ctypes, csv, json, math, os, queue, threading, time, tkinter as tk
from collections import Counter, deque
from pathlib import Path
from tkinter import ttk
from catalog import HERE,catalogue,dictionary
from playback import Playback,INSTANCE
from group_probe import Groups
from session import Session,detail_clip
from readout import ConsecutiveNoiseFilter
from audio_gate import AudioGate
from calculated import wanted_audio
from audio_forward import forwardable_audio
from movement_trace import MovementTrace

BUILD=json.loads((HERE/'build.json').read_text(encoding='utf-8'))
UNKNOWN='Actor unresolved'

class Capture:
    def __init__(self, feed=None):
        self.feed=feed
        self.stop=threading.Event();self.pause=threading.Event();self.done=threading.Event();self.startup_ready=threading.Event()
        self.capture_audio_lost=0
        self.ui=queue.SimpleQueue();self.events=queue.Queue(8192);self.manual_notes=queue.Queue();self.lost=0
        self.index_status='Preparing selected animation resources…'
        self.readout_noise=ConsecutiveNoiseFilter(threshold=50)
        self.audio_ready=threading.Event();self.audio_status=None;self.movement_inputs=queue.Queue(128)
    def msg(self,m,data):
        try:self.events.put_nowait(m)
        except queue.Full:self.lost+=1
    def run(self):
        from winread import Reader
        report=None;movement=None;reader=None;game=None;agent=None;audio_agent=None;audio_file=None;audio_gate=None;audio_events=queue.Queue(2048);audio_lost=0;notes=Counter();self.capture_counts=notes;index=json.loads((HERE/'seed.json').read_text(encoding='utf-8'))
        supplemental=json.loads((HERE/'supplemental_index.json').read_text(encoding='utf-8'))
        def merge_extra(idx):
            for k,v in supplemental.items():idx[k]=sorted(set(idx.get(k,[]))|set(v))
            return idx
        cache=json.loads((HERE/'clip_index_cache.json').read_text(encoding='utf-8')).get('index',{})
        for k,v in cache.items():index[k]=sorted(set(index.get(k,[]))|set(v))
        index=merge_extra(index)
        paths=catalogue();background=None;indexed=[];detach=threading.Event();reason=[];samples=0
        owner_peak=0;stage='Starting';info={};index_issues=[];index_paths=0;index_finished=False
        audio_counts=Counter();audio_missing=Counter();audio_targets=json.loads((HERE/'audio_targets.json').read_text(encoding='utf-8'));target_leaves={n.rsplit('/',1)[-1] for n in audio_targets['names']}
        try:
            event_catalog=json.loads((HERE/'event_catalog.json').read_text(encoding='utf-8'))
            report=Session(getattr(self,'results',HERE.parent/'Results'),paths,event_catalog)
            movement=MovementTrace(report.folder/'movement_trace.jsonl',self.movement_inputs)
            if self.feed:
                old_timeline=report._timeline
                def feed_timeline(row):
                    movement.observe(row)
                    self.feed(row)
                    old_timeline(row)
                report._timeline=feed_timeline
            def push_row(row):
                if not row:return
                # The noise detector follows the default live readout, not hidden cosmetic,
                # routine, unresolved, or diagnostic rows. Raw files are already written.
                eligible=True
                if row.get('kind')=='animation' and (row.get('unresolved') or row.get('detail') or row.get('routine')):
                    eligible=False
                elif row.get('kind')=='event' and row.get('noisy'):
                    eligible=False
                elif row.get('kind')=='rumble' and row.get('change') not in ('start','stop','zero'):
                    eligible=False
                if eligible:
                    before=len(self.readout_noise.records)
                    accepted=self.readout_noise.accept(row)
                    row['noise_suppressed']=not accepted
                    if len(self.readout_noise.records)>before:
                        rec=self.readout_noise.records[-1]
                        report.readout_filter(row,rec['identity'],rec['consecutive_count'],rec['threshold'])
                else:
                    row['noise_suppressed']=False
                if not self.feed:self.ui.put(('row',row))
            import frida
            dev=frida.get_local_device();game=dev.attach('MadMax.exe')
            def detached(why,*extra):reason.append(str(why));detach.set()
            game.on('detached',detached)
            js=(HERE/'anchors.js').read_text(encoding='utf-8').replace('__BUILD__',json.dumps(BUILD)).replace('__NATIVE__',json.dumps((HERE/'probes.c').read_text(encoding='utf-8')))
            agent=game.create_script(js);agent.on('message',self.msg);agent.load()
            api=agent.exports_sync;info=api.info();report.note('connected',**info)
            # Separate, optional audio agent. No synchronous audio RPC in the motor scheduler.
            # Audio metadata stays in a dedicated file; successful playback observations also feed isolated test decisions.
            def audio_note(typ,**kw):
                if audio_file:
                    audio_file.write(json.dumps({'type':typ,'host_ms':report.ms(),'host_utc_ms':report.utc(),**kw},separators=(',',':'))+'\n')
            def audio_msg(m,data):
                nonlocal audio_lost
                try:audio_events.put_nowait(m)
                except queue.Full:audio_lost+=1;self.capture_audio_lost+=1
            def audio_drain(limit=128):
                for _ in range(limit):
                    try:m=audio_events.get_nowait()
                    except queue.Empty:break
                    if m.get('type')=='send':
                        ev=m.get('payload') or {}
                        if isinstance(ev,dict):
                            batch=ev.get('rows',[]) if ev.get('type')=='audio_batch' else [ev]
                            for row in batch:
                                if not isinstance(row,dict):continue
                                audio_note(str(row.get('type','audio_unknown')),**{k:v for k,v in row.items() if k!='type'})
                                if row.get('type')=='audio_playback':
                                    name=str(row.get('name') or '').lower().replace('\\','/').strip().removesuffix('.wav').removesuffix('.mp3');leaf=name.rsplit('/',1)[-1]
                                    if name:audio_counts[(row.get('layer',''),name,row.get('identity_route',''),bool(row.get('paused')),row.get('result'))]+=1
                                    else:audio_missing[row.get('layer','')]+=1
                                    if self.feed and forwardable_audio(row,target_leaves):self.feed(row)
                                    elif self.feed and wanted_audio(leaf):self.feed(dict(row,type="field_audio"))
                                    elif self.feed and any(k in leaf for k in ('explos','explod','deton','blast','thunder','wall','slam','concrete','debris','crash','bodyhit')):
                                        self.feed(dict(row,type='field_audio'))
                                if row.get('type')=='audio_inventory':
                                    self.audio_status=row
                                    self.ui.put(('status','Audio metadata: '+str(row.get('status'))))
                                    if row.get('ready'):self.audio_ready.set()
                                    elif self.feed and not self.stop.is_set():raise RuntimeError('Required FMOD playback/name hooks unavailable: '+str(row))
                                if row.get('type')=='audio_install_error' and self.feed and not self.stop.is_set():raise RuntimeError('FMOD hook install failed: '+str(row.get('error')))
                    elif m.get('type')=='error':
                        audio_note('audio_agent_error',error=m.get('description'),stack=m.get('stack'))
                        if self.feed and not self.stop.is_set():raise RuntimeError('Audio agent: '+str(m.get('description')))
            def audio_post(msg):
                if audio_agent:
                    try:audio_agent.post(msg)
                    except Exception as e:audio_note('audio_post_failed',error=str(e))
            try:
                audio_file=(report.folder/'audio_observations.jsonl').open('w',encoding='utf-8',buffering=16384)
                if os.environ.get('HFMDK_AUDIO','1')!='0':
                    audio_agent=game.create_script((HERE/'audio_observer.js').read_text(encoding='utf-8').replace('__QUERY_NAMES__','true' if os.environ.get('HFMDK_AUDIO_QUERY','1')!='0' else 'false'))
                    audio_agent.on('message',audio_msg);audio_agent.load()
                    audio_post({'type':'audio_lease'})
                else:
                    audio_note('audio_disabled',reason='HFMDK_AUDIO=0')
                    if self.feed:raise RuntimeError('Audio disabled; required for isolated test')
            except Exception as e:
                report.note('audio_setup_warning',message=str(e));audio_note('audio_setup_warning',error=str(e));audio_gate=None
                if self.feed:raise
            audio_deadline=time.monotonic()+20
            get_tick=ctypes.windll.kernel32.GetTickCount64;get_tick.restype=ctypes.c_ulonglong
            reader=Reader(info['pid']);runtime=Playback(reader,int(info['base'],16),BUILD,info['bounds'])
            groups=Groups(reader,int(info['base'],16),BUILD,info['bounds'],lambda typ,**kw:report.note(typ,**kw))
            ext_rigs={};ext_direct={};ext_actor=None;ext_lookup=0.;ext_prev={};ext_last_log=0.
            def prep():
                try:
                    try:ctypes.windll.kernel32.SetThreadPriority(ctypes.windll.kernel32.GetCurrentThread(),-1)
                    except Exception:pass
                    def progress(name,i,total):
                        self.index_status=f'Indexing animation resources {i}/{total}: {name}'
                        self.ui.put(('status',self.index_status))
                    indexed.append(dictionary(Path(info['path']).parent,progress,self.stop.is_set))
                except Exception as e:indexed.append((None,[str(e)]))
            background=threading.Thread(target=prep,name='HFMDK archive index',daemon=True);background.start()
            last_audio_lease=0.;last_anchor=0;anchor=None;roots={};rigs={};old_path=None;inventoried=set();prev_owned={};last_lookup=last_ui=0;paused=False;was_indexed=False;owned_since={};direct=False
            while not self.stop.is_set() and not detach.is_set():
                now=time.monotonic()
                if audio_file:audio_drain()
                if movement:movement.poll()
                if self.feed and not self.audio_ready.is_set() and now>audio_deadline:raise RuntimeError('Timed out waiting for required FMOD playback/name hooks')
                if audio_agent and now-last_audio_lease>=.35:
                    audio_post({'type':'audio_lease'});last_audio_lease=now
                if audio_gate:audio_gate.tick(now)
                if indexed and not was_indexed:
                    idx,index_issues=indexed[0];was_indexed=True;index_finished=True
                    if idx:index=merge_extra(idx)
                    index_paths=len({p for vv in index.values() for p in vv})
                    report.note('catalogue',issues=index_issues,paths=index_paths,reference_paths=len(paths),containers_to_index=len({(r['first_archive'],r['container_hash']) for r in paths.values()}))
                    self.ui.put(('status',f'Animation index ready · {index_paths:,} fingerprints mapped'))
                if self.pause.is_set()!=paused:
                    paused=self.pause.is_set();api.pause(paused);report.note('pause',value=paused)
                    if paused and audio_gate:audio_gate.close('observer paused')
                    anchor=None;roots={};rigs={};prev_owned={};owned_since={};last_lookup=0;last_anchor=0;report.prev.clear()
                    ext_rigs={};ext_direct={};ext_actor=None;ext_lookup=0.;ext_prev={}
                    while True:
                        try:self.events.get_nowait()
                        except queue.Empty:break
                # Drain native Frida messages; the JS agent batches high-volume signals.
                native_rows=[]
                for _ in range(2048):
                    try:m=self.events.get_nowait()
                    except queue.Empty:break
                    if m.get('type')=='error':raise RuntimeError(m.get('stack') or m.get('description','Frida agent error'))
                    payload=m.get('payload',{})
                    batch=payload if isinstance(payload,list) else [payload]
                    for ev in batch:
                        if not isinstance(ev,dict):continue
                        typ=ev.get('type')
                        if typ=='note':report.note('agent_note',message=ev.get('message'))
                        elif typ=='hook_note':report.note('hook_note',name=ev.get('name'),message=ev.get('message'))
                        elif typ=='hook_status':report.note('hook_status',**{k:v for k,v in ev.items() if k!='type'})
                        elif typ in ('decoder_audit','decoder_summary'):report.note(typ,**{k:v for k,v in ev.items() if k!='type'})
                        elif typ=='agent_queue_dropped':notes['agent_queue_drops']+=int(ev.get('count',0))
                        elif paused:continue
                        elif typ=='anchor':
                            last_anchor=now;a=(ev.get('key'),ev.get('wrapped',[])+ev.get('conversion',[]),ev.get('registers',[]))
                            if a!=anchor:
                                anchor=a;last_lookup=0;prev_owned={};report.note('player_reference',key=a[0],wrapped=a[1],native_returns=a[2])
                        elif typ=='pose':
                            # Keep native batches local for this loop iteration.
                            native_rows.extend(ev.get('rows',[]));notes['native_table_overflows']=max(notes['native_table_overflows'],int(ev.get('full_table',0)))
                        elif typ=='collision':
                            report.note('player_vehicle_collision_damage',agent_ms=ev.get('agent_ms'),agent_utc_ms=ev.get('utc_ms'))
                            report.vehicle_writer.writerow([report.ms(),report.utc(),'Player vehicle takes collision damage',2]);push_row({'display':'Player vehicle took collision damage','actor':'Max vehicle','evidence':'Game event','actor_hint':'','detail':False,'routine':False,'kind':'event','category':'event'})
                        elif typ=='native_rumble':
                            row=report.rumble_row(ev,report.ms(),int(time.time()*1000));push_row(row);notes['native_rumble_changes']+=1
                        elif typ in ('game_event','event_registration','graph_output','combat_move','vehicle_telemetry','weapon_signal_candidate','camera_shake_candidate','parry_progress','unblockable_icon','boarding_action','player_vehicle_candidate','weapon_selection_candidate'):
                            row=report.event(ev,report.ms(),int(time.time()*1000));push_row(row);notes['gameplay_events']+=1
                        elif typ=='ready':report.note('agent_ready',**{k:v for k,v in ev.items() if k!='type'})
                        elif typ=='dropped':notes['agent_queue_drops']+=int(ev.get('count',0))
                        elif typ=='hook_error':report.note('hook_error',**{k:v for k,v in ev.items() if k!='type'})
                # Manual player notes use host time and are synchronized with all other channels.
                while True:
                    try:note=self.manual_notes.get_nowait()
                    except queue.Empty:break
                    label_type,text=(note if isinstance(note,tuple) and len(note)==2 else ('Action',note))
                    row=report.manual_note(text,label_type);push_row(row)
                if not paused and anchor and anchor[0] and now-last_anchor<2.5:
                    fresh=True
                else:fresh=False
                if not fresh:roots={};rigs={};prev_owned={}
                elif now-last_lookup>=.75:
                    last_lookup=now;roots=runtime.roots(anchor[1]);direct=True
                    if not roots:roots=runtime.roots(anchor[2]);direct=False
                    rigs={}
                    if len(roots)==1:
                        actor=next(iter(roots))
                        if actor not in inventoried:
                            report.note('player_fields',actor=hex(actor),fields=runtime.field_inventory(actor));inventoried.add(actor)
                        for r,(route,strong) in runtime.linked_model_rigs(actor).items():rigs[r]=('Max' if direct and strong else UNKNOWN,actor,route)
                        for r,route in runtime.owned_rigs(actor).items():
                            inside=len(route)==1 or route[-1][1]+8<=info['bounds'].get(INSTANCE,8)
                            scope='Max' if direct and inside else UNKNOWN
                            if r not in rigs or scope=='Max':rigs[r]=(scope,actor,route)
                    current=(roots,rigs)
                    if current!=old_path:report.note('ownership_route',actors=roots,rigs=rigs);old_path=current
                # Isolation 01: rotating discovery and all validated control arrays.
                groups.set_root(next(iter(roots)) if fresh and len(roots)==1 and direct else None)
                if not paused:groups.discover_step()
                owned={}
                for rig,(scope,actor,route) in rigs.items():
                    for c,(b,t,w,off,i) in runtime.controls(rig).items():
                        if c in owned and owned[c][3]!=rig:owned[c]=(b,t,w,rig,off,i,UNKNOWN)
                        else:owned[c]=(b,t,w,rig,off,i,scope)
                if paused:
                    if now-last_ui>1:self.ui.put(('status','Paused for cutscene. Resume in gameplay.'));last_ui=now
                    self.stop.wait(.08);continue
                samples+=len(native_rows)
                def record(owner,c,b,clip,t,w,source,rr=None,slot=None,ix=None,calls=0,first=None,last=None,names_override=None):
                    if not clip or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in (t,w)):return
                    names=index.get(clip[0],[]) if names_override is None else names_override
                    if audio_gate and names:audio_gate.observe(names,t,clip[1],w,now)
                    cats=sorted({paths[n].get('category','other') if n in paths else n.split('/')[3] if len(n.split('/'))>3 else 'other' for n in names})
                    row=report.row(owner,c,b,clip,t,w,names,cats,source,now,rr,slot,ix,calls,first,last)
                    if row:
                        notes['unresolved_animation_transitions' if row.get('unresolved') else 'named_animation_transitions']+=1
                        push_row(row)
                poll_mark=set();tick=get_tick();clips={}
                def resolve(binding):
                    if binding not in clips:clips[binding]=runtime.clip(binding)
                    return clips[binding]
                for cc,bb,first,last,t,w,count,bits in native_rows:
                    c,b=int(cc,16),int(bb,16);entry=owned.get(c);old=prev_owned.get(c)
                    if not b:continue
                    if last>tick or tick-last>500:notes['stale_native_rows']+=1;continue
                    clip=resolve(b)
                    if not clip:
                        notes['native_unresolved_binding']+=1
                        if notes['native_unresolved_binding']<=12:report.note('unresolved_binding',control=cc,binding=bb,binding_type=runtime.typed(b)[0])
                        continue
                    if clip[0] not in index:notes['native_unindexed_clip_rows']+=1
                    verified=bool(entry and old and entry[0]==old[0]==b and entry[3:]==old[3:] and owned_since.get(c,tick)<=first<=last<=tick)
                    owner=entry[6] if verified else UNKNOWN
                    if verified:poll_mark.add((c,b))
                    record(owner,c,b,clip,t,w,'native pose sample' if bits&3 else 'native update clock',entry[3] if verified else None,entry[4] if verified else None,entry[5] if verified else None,count,first,last)
                for c,(b,t,w,r,off,i,scope) in owned.items():
                    if (c,b) not in poll_mark:record(scope,c,b,resolve(b),t,w,'control clock',r,off,i)
                # Group membership is corroborating evidence, not proof of actor ownership.
                if groups.root and not paused:
                    for c,b,t,w,g,i in groups.poll_step():
                        clip=resolve(b)
                        if not clip:continue
                        names=index.get(clip[0],[])
                        if not names:continue
                        # Admit only uniquely player/companion asset families; shared aliases
                        # remain logged through the original global sampler.
                        if not all('/mmax/' in x.lower() or '/chumbucket/' in x.lower() for x in names):continue
                        record(UNKNOWN,c,b,clip,t,w,'group control clock',None,g,i)
                    groups.members={c:{g:v for g,v in m.items() if now-v<3} for c,m in groups.members.items() if any(now-v<3 for v in m.values())}
                owned_since={c:(owned_since.get(c,tick) if c in prev_owned and prev_owned[c][0]==e[0] and prev_owned[c][3:]==e[3:] else tick) for c,e in owned.items()}
                prev_owned=owned;owner_peak=max(owner_peak,sum(v[6]=='Max' for v in owned.values()))
                if now-last_ui>=.5:
                    last_ui=now;report.file.flush();report.pending.flush();report.events.flush();report.rumble.flush()
                    max_rows=sum(v for (o,_),v in report.counts.items() if o=='Max')
                    pending_rows=sum(v for (o,_),v in report.counts.items() if o==UNKNOWN)
                    chum_rows=len(report.unique_chum)
                    stage='Player control linked' if any(e[6]=='Max' for e in owned.values()) else ('Player reference found · animation ownership unresolved' if roots else ('Player reference observed · character route unresolved' if anchor and anchor[0] else 'Waiting for player reference'))
                    self.ui.put(('status',f'{stage}  |  Named Max fingerprints {len(report.unique)}  |  Chumbucket {chum_rows}  |  pending ownership {pending_rows:,}  |  unknown samples {notes["native_unindexed_clip_rows"]:,}  |  repeat-muted {len(self.readout_noise.muted)}'))
                    if len(report.prev)>8192:report.prev={k:v for k,v in report.prev.items() if now-v[2]<10}
                native_rows=[]
                if not self.feed or self.audio_ready.is_set():self.startup_ready.set() # Reader loop AND required audio hooks.
                self.stop.wait(.025)
            if reason:report.note('game_detached',reason=reason)
        except Exception as e:
            stage=str(e)
            while not self.events.empty():
                try:message=self.events.get_nowait()
                except queue.Empty:break
                if message.get('type')=='error':stage=message.get('description') or stage;break
            self.ui.put(('error',stage))
            if report:report.note('error',message=stage)
        finally:
            self.stop.set()
            if background and background.is_alive():background.join(timeout=2)
            if agent and not detach.is_set():
                try:
                    final_decoder_stats=agent.exports_sync.finish()
                    if report and isinstance(final_decoder_stats,dict):report.note('decoder_summary_final',routes=final_decoder_stats,cumulative=True)
                except Exception:pass
            if audio_gate:
                try:audio_gate.close('observer stopped')
                except Exception:pass
            if audio_agent and not detach.is_set():
                try:audio_agent.exports_sync.finish()
                except Exception:pass
                try:audio_agent.unload()
                except Exception:pass
            if audio_file:
                try:
                    audio_drain(2048);audio_note('audio_capture_summary',host_queue_drops=audio_lost,unresolved_by_layer=dict(audio_missing));audio_file.close()
                    with (report.folder/'audio_name_inventory.csv').open('w',encoding='utf-8-sig',newline='') as f:
                        w=csv.writer(f);w.writerow(['layer','runtime_name','identity_route','paused','result','observations','catalogue_family_hints','candidate_sample_ordinals_not_event_ids'])
                        for (layer,name,route,paused,result),num in audio_counts.most_common():
                            leaf=name.rsplit('/',1)[-1];w.writerow([layer,name,route,paused,result,num,';'.join(audio_targets['monitor_names'].get(leaf,[])),json.dumps(audio_targets['sample_ordinals'].get(leaf,[]))])
                except Exception:pass
            if movement:movement.close()
            if game:
                try:game.detach()
                except Exception:pass
            if reader:reader.close()
            try:
                if report:
                    path=report.finish(dict(last_status=stage,host_queue_drops=self.lost,native_batches_rows=samples,
                        peak_confirmed_controls=owner_peak,diagnostic_counts=dict(notes),indexed_gameplay_paths=len({p for vv in index.values() for p in vv}),
                        archive_index_finished=index_finished,archive_index_issues=index_issues,game=info,detached=reason,
                        readout_noise=self.readout_noise.summary()))
                    if path:self.ui.put(('saved',str(path)))
            finally:self.done.set()

def main():
    cap=Capture();root=tk.Tk();root.title('HF-MDK · Max + Chumbucket Animation Readout Observer 11');root.geometry('1240x760');root.minsize(1040,640);root.attributes('-topmost',True)
    frame=ttk.Frame(root,padding=8);frame.pack(expand=True,fill='both')
    status=tk.StringVar(value='Connecting to MadMax.exe…');ttk.Label(frame,textvariable=status,wraplength=1200).pack(anchor='w')
    ttk.Label(frame,text='Live animation readout shows named resource matches only. Unresolved spline fingerprints remain in the raw capture and can be revealed for diagnostics.',wraplength=1200).pack(anchor='w',pady=(2,4))

    toolbar=ttk.Frame(frame);toolbar.pack(fill='x',pady=5)
    show_pending=tk.BooleanVar(value=True);details=tk.BooleanVar(value=False);routine=tk.BooleanVar(value=False)
    chum=tk.BooleanVar(value=True);native=tk.BooleanVar(value=True);events=tk.BooleanVar(value=True)
    noisy=tk.BooleanVar(value=False);rumble_detail=tk.BooleanVar(value=False)
    unresolved=tk.BooleanVar(value=False);repeat_filter=tk.BooleanVar(value=True)
    for label,var in [('Owner-pending',show_pending),('Face / hair / hands',details),('Routine movement',routine),
                      ('Chumbucket assets',chum),('Native rumble',native),('Gameplay events',events),
                      ('Noisy signals',noisy),('Rumble updates',rumble_detail)]:
        ttk.Checkbutton(toolbar,text=label,variable=var).pack(side='left',padx=(0,7))
    readout_bar=ttk.Frame(frame);readout_bar.pack(fill='x',pady=(0,4))
    ttk.Label(readout_bar,text='Readout:').pack(side='left',padx=(0,6))
    ttk.Checkbutton(readout_bar,text='Unresolved fingerprints',variable=unresolved).pack(side='left',padx=(0,10))
    ttk.Checkbutton(readout_bar,text='50-repeat filter',variable=repeat_filter).pack(side='left',padx=(0,10))
    pause=tk.BooleanVar(value=False)
    ttk.Checkbutton(toolbar,text='Pause for cutscene',variable=pause,command=lambda:cap.pause.set() if pause.get() else cap.pause.clear()).pack(side='left',padx=(5,0))
    ttk.Button(toolbar,text='Finish & save',command=cap.stop.set).pack(side='right')

    note_frame=ttk.Frame(frame);note_frame.pack(fill='x',pady=(0,6))
    ttk.Label(note_frame,text='Label type').pack(side='left')
    note_type=tk.StringVar(value='Action')
    note_kind=ttk.Combobox(note_frame,textvariable=note_type,values=('Action','Variant','Phase','Native rumble','Other'),state='readonly',width=15)
    note_kind.pack(side='left',padx=(5,8))
    ttk.Label(note_frame,text='Observation').pack(side='left')
    note_var=tk.StringVar();entry=ttk.Entry(note_frame,textvariable=note_var);entry.pack(side='left',fill='x',expand=True,padx=5)
    def add_note(_event=None):
        text=note_var.get().strip()
        if text:
            try:cap.manual_notes.put_nowait((note_type.get(),text))
            except queue.Full:pass
            note_var.set('')
    ttk.Button(note_frame,text='Add timestamped label',command=add_note).pack(side='left',padx=(2,0))
    entry.bind('<Return>',add_note)

    table_frame=ttk.Frame(frame);table_frame.pack(fill='both',expand=True)
    table=ttk.Treeview(table_frame,columns=('name','actor','evidence'),show='headings')
    for k,label,w in [('name','Full animation path / event / rumble',790),('actor','Asset / actor hint',210),('evidence','Source',160)]:
        table.heading(k,text=label);table.column(k,width=w,stretch=(k=='name'))
    vbar=ttk.Scrollbar(table_frame,orient='vertical',command=table.yview)
    hbar=ttk.Scrollbar(table_frame,orient='horizontal',command=table.xview)
    table.configure(yscrollcommand=vbar.set,xscrollcommand=hbar.set)
    table.grid(row=0,column=0,sticky='nsew');vbar.grid(row=0,column=1,sticky='ns');hbar.grid(row=1,column=0,sticky='ew')
    table_frame.rowconfigure(0,weight=1);table_frame.columnconfigure(0,weight=1)

    detail_frame=ttk.LabelFrame(frame,text='Selected item details',padding=5);detail_frame.pack(fill='x',pady=(6,0))
    detail_text=tk.Text(detail_frame,height=6,wrap='word',state='disabled')
    detail_scroll=ttk.Scrollbar(detail_frame,orient='vertical',command=detail_text.yview)
    detail_text.configure(yscrollcommand=detail_scroll.set)
    detail_text.pack(side='left',fill='both',expand=True);detail_scroll.pack(side='right',fill='y')

    closing=False;error='';history=deque(maxlen=1600);item_rows={}
    def set_detail(r):
        detail_text.configure(state='normal');detail_text.delete('1.0','end')
        detail_text.insert('1.0',r.get('details_text','No additional details for this row.'))
        detail_text.configure(state='disabled')
    def visible_row(r):
        if repeat_filter.get() and r.get('noise_suppressed'):return False
        if r['kind']=='animation':
            if r.get('actor_hint')=='Chumbucket asset candidate' and not chum.get():return False
            if r.get('owner_status')==UNKNOWN and not show_pending.get():return False
            if r.get('unresolved') and not unresolved.get():return False
            if r.get('detail') and not details.get():return False
            if r.get('routine') and not routine.get():return False
            return True
        if r['kind']=='rumble':
            if not native.get():return False
            if not rumble_detail.get() and r.get('change') not in ('start','stop','zero'):return False
            return True
        if r['kind'] in ('event','note'):
            if not events.get():return False
            if r.get('noisy') and not noisy.get():return False
            return True
        return True
    def insert_row(r,index='end'):
        iid=table.insert('',index,values=(r.get('display',''),r.get('actor',''),r.get('evidence','')))
        item_rows[iid]=r
        return iid
    def repaint(*_):
        table.delete(*table.get_children());item_rows.clear()
        visible=[x for x in history if visible_row(x)]
        for r in reversed(visible[-220:]):insert_row(r,'end')
        set_detail(item_rows[table.selection()[0]]) if table.selection() and table.selection()[0] in item_rows else set_detail({'details_text':'Select an animation, event, rumble episode or label note to inspect its full details.'})
    def selected(_event=None):
        sel=table.selection()
        if sel and sel[0] in item_rows:set_detail(item_rows[sel[0]])
    table.bind('<<TreeviewSelect>>',selected)
    for v in (show_pending,details,routine,chum,native,events,noisy,rumble_detail,unresolved,repeat_filter):v.trace_add('write',repaint)
    def close():
        nonlocal closing
        closing=True;cap.stop.set()
        if cap.done.is_set():root.destroy()
    root.protocol('WM_DELETE_WINDOW',close)
    def refresh():
        nonlocal error
        for _ in range(1500):
            try:k,msg=cap.ui.get_nowait()
            except queue.Empty:break
            if k=='status':status.set(msg)
            elif k=='error':error=msg;status.set(error)
            elif k=='saved':status.set((error+' · ' if error else '')+'Saved '+msg)
            elif k=='row':
                history.append(msg)
                if visible_row(msg):
                    iid=insert_row(msg,0)
                    children=table.get_children()
                    if len(children)>220:
                        old=children[-1];table.delete(old);item_rows.pop(old,None)
        if closing and cap.done.is_set():root.destroy();return
        root.after(120,refresh)
    set_detail({'details_text':'Select an animation, event, rumble episode or label note to inspect its full details.'})
    threading.Thread(target=cap.run,daemon=True).start();refresh();root.mainloop()

if __name__=='__main__':main()
