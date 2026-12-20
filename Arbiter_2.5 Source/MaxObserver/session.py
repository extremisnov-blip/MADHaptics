"""Session storage for animation playback, gameplay events and native rumble."""
import csv, json, time, zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path


def detail_clip(names,categories):
    if categories and all(c in ('generic_face','generic_hands','accessory') for c in categories):return True
    markers=('_hair_','_brow_','_eyelid_','_blink_','_accessory_','_accessories_','_goggles_sway_','_holster_sway_')
    return bool(names) and all(any(m in n.rsplit('/',1)[-1] for m in markers) for n in names)


def routine_clip(names):
    if not names:return False
    routine=('_gn_idle_relax','_gn_idle_alert','_gn_run_relax','_gn_walk_relax','_gn_jog_relax','_gn_sprint')
    exceptions=('sprint_initial','sprint_barge','sprint_turn','evade','jump','land','heal','charge')
    joined=' '.join(names).lower()
    if any(x in joined for x in exceptions):return False
    return any(x in joined for x in routine)


def actor_hint(names,paths):
    scopes=set()
    for n in names:
        p=paths.get(n,{})
        s=p.get('actor_scope','')
        if 'Chumbucket' in s or '/core_npc/chumbucket/' in n:scopes.add('Chumbucket')
        elif 'Max' in s or '/characters/mmax/' in n:scopes.add('Max')
        elif n:scopes.add('Other')
    if scopes=={'Max'}:return 'Max asset candidate'
    if scopes=={'Chumbucket'}:return 'Chumbucket asset candidate'
    if scopes=={'Max','Chumbucket'}:return 'Shared / ambiguous asset'
    if scopes:return 'Other / unclassified asset'
    return 'Unindexed'


def noisy_event(e):
    """Signals retained in raw files but hidden from the live list by default."""
    typ=e.get('type')
    name=str(e.get('name',''))
    return typ in ('parry_progress','unblockable_icon') or (typ=='weapon_signal_candidate' and name=='weapon_reload')


class Discard:
    """Keep the live feed active while discarding optional report output."""
    def __truediv__(self,name):return self
    def mkdir(self,**kw):pass
    def open(self,*args,**kw):return self
    def write(self,data):return len(data)
    def flush(self):pass
    def close(self):pass
    def __enter__(self):return self
    def __exit__(self,*args):pass

class Session:
    def __init__(self,base,paths=None,event_catalog=None):
        self.paths=paths or {};self.event_catalog=event_catalog or {}
        now=datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        if base is None:base=Discard()
        self.folder=base/('MaxChumPlayback_'+now);self.folder.mkdir(parents=True)
        self.log=(self.folder/'diagnostics.jsonl').open('w',encoding='utf8',buffering=65536)
        self.file=(self.folder/'playback.csv').open('w',newline='',encoding='utf-8-sig')
        self.writer=csv.writer(self.file)
        self.columns=['ms','utc_ms','evidence','owner','asset_actor_hint','control','binding','clip_object','clip_fingerprint','clock_s','duration_s','weight','category','animation_group','clip_paths','native_calls','first_sample_tick_ms','last_sample_tick_ms','skeleton','control_array_offset','control_index','graph_clip_ids','authored_cue_count','authored_cue_names','authored_cue_times']
        self.writer.writerow(self.columns)
        self.pending=(self.folder/'actor_unresolved.csv').open('w',newline='',encoding='utf-8-sig')
        self.pending_writer=csv.writer(self.pending);self.pending_writer.writerow(self.columns)
        self.vehicle=(self.folder/'vehicle_events.csv').open('w',newline='',encoding='utf-8-sig')
        self.vehicle_writer=csv.writer(self.vehicle);self.vehicle_writer.writerow(['ms','utc_ms','event','id'])
        self.events=(self.folder/'events.csv').open('w',newline='',encoding='utf-8-sig')
        self.event_writer=csv.writer(self.events);self.event_writer.writerow(['host_ms','host_utc_ms','agent_ms','agent_utc_ms','type','channel','name','label','id','hit_count','caller_rva','thread_id','details_json'])
        self.rumble=(self.folder/'native_rumble.csv').open('w',newline='',encoding='utf-8-sig')
        self.rumble_writer=csv.writer(self.rumble);self.rumble_writer.writerow(['host_ms','host_utc_ms','agent_ms','agent_utc_ms','module','user_index','left_raw','right_raw','left_norm','right_norm','change','status','caller_rva','known_native_callsite','thread_id'])
        self.labels=(self.folder/'label_notes.csv').open('w',newline='',encoding='utf-8-sig')
        self.label_writer=csv.writer(self.labels);self.label_writer.writerow(['ms','utc_ms','label_type','label'])
        self.markers=(self.folder/'animation_markers.csv').open('w',newline='',encoding='utf-8-sig')
        self.marker_writer=csv.writer(self.markers)
        self.marker_writer.writerow(['host_ms','host_utc_ms','marker_type','animation_paths','clip_fingerprint','graph_clip_ids','control','duration_s','clock_s','weight','owner_status','asset_actor_hint','authored_cue_names','authored_cue_times'])
        self.readout_filters=(self.folder/'readout_filters.csv').open('w',newline='',encoding='utf-8-sig')
        self.readout_filter_writer=csv.writer(self.readout_filters)
        self.readout_filter_writer.writerow(['host_ms','host_utc_ms','category','identity','display','consecutive_count','threshold','policy'])
        self.timeline=(self.folder/'timeline.jsonl').open('w',encoding='utf8',buffering=65536)
        self.counts=Counter();self.unique=set();self.unique_chum=set();self.prev={};self.event_counts=Counter();self.noisy_event_counts=Counter();self.rumble_rows=[]
        self.animation_inventory={};self.event_inventory={};self.marker_count=0;self.readout_filter_count=0
        self.start=time.monotonic();self.start_utc_ms=int(time.time()*1000)

    def ms(self):return round((time.monotonic()-self.start)*1000)
    def utc(self,ms=None):return self.start_utc_ms+(self.ms() if ms is None else int(ms))
    def _timeline(self,row):self.timeline.write(json.dumps(row,separators=(',',':'))+'\n')

    def note(self,kind,**details):
        # Preserve Frida timestamps separately from the host's canonical clock.
        details=dict(details)
        agent_ms=details.pop('agent_ms',None)
        if agent_ms is None:agent_ms=details.pop('ms',None)
        agent_utc_ms=details.pop('agent_utc_ms',None)
        if agent_utc_ms is None:agent_utc_ms=details.pop('utc_ms',None)
        details.pop('type',None)
        row={'ms':self.ms(),'utc_ms':self.utc(),'type':kind}
        if agent_ms is not None:row['agent_ms']=agent_ms
        if agent_utc_ms is not None:row['agent_utc_ms']=agent_utc_ms
        row.update(details)
        self.log.write(json.dumps(row,separators=(',',':'))+'\n');self.log.flush()

    def row(self,owner,control,binding,clip,clock,weight,names,categories,source,now,rig=None,slot=None,idx=None,calls=0,first=None,last=None):
        if not clip or not all(isinstance(v,(int,float)) for v in (clock,weight)):return None
        key,duration,obj,kind=clip
        if not (-.02<=clock<=duration+.05) or not 0<weight<=1.01:return None
        names=sorted(set(names));cats=sorted(set(categories));hint=actor_hint(names,self.paths)
        tag=(owner,control);identity=(binding,obj,key);prev=self.prev.get(tag)
        same=bool(prev and prev[0]==identity and now-prev[2]<.6)
        changed=not same or clock<prev[1]-.02
        moving=same and abs(clock-prev[1])>.0001
        if source.endswith('clock') and not moving:
            self.prev[tag]=(identity,clock,now,prev[3] if same else False);return None
        if same and not prev[3]:changed=True
        self.prev[tag]=(identity,clock,now,True)
        self.counts[(owner,source)]+=1
        if key and hint=='Max asset candidate':self.unique.add(key)
        if key and hint=='Chumbucket asset candidate':self.unique_chum.add(key)
        graph_ids=sorted({self.paths.get(n,{}).get('graph_clip_id','') for n in names if self.paths.get(n,{}).get('graph_clip_id','')})
        cue_names=sorted({self.paths.get(n,{}).get('authored_cue_names','') for n in names if self.paths.get(n,{}).get('authored_cue_names','')})
        cue_times=sorted({self.paths.get(n,{}).get('authored_cue_times','') for n in names if self.paths.get(n,{}).get('authored_cue_times','')})
        cue_count=max([int(self.paths.get(n,{}).get('authored_cue_count') or 0) for n in names] or [0])
        groups=sorted({self.paths.get(n,{}).get('animation_group','') for n in names if self.paths.get(n,{}).get('animation_group','')})
        hm=self.ms();hu=self.utc(hm)
        row=[hm,hu,source,owner,hint,hex(control),hex(binding),hex(obj),key,round(clock,5),round(duration,5),round(weight,4),' | '.join(cats),' | '.join(groups),' | '.join(names),calls,first,last,hex(rig) if rig else '',slot,idx,' | '.join(graph_ids),cue_count,' | '.join(cue_names),' | '.join(cue_times)]
        writer=self.writer if owner=='Max' else self.pending_writer;writer.writerow(row)
        # Compact one-row-per-resource inventory, while retaining every raw sample above.
        inv_key=(key,tuple(names))
        inv=self.animation_inventory.get(inv_key)
        if inv is None:
            inv={'fingerprint':key,'paths':names,'asset_actor_hint':hint,'first_seen_ms':hm,'last_seen_ms':hm,'observations':0,
                 'duration_s':round(duration,5),'min_clock_s':round(clock,5),'max_clock_s':round(clock,5),'max_weight':round(weight,4),
                 'graph_clip_ids':set(graph_ids),'authored_cue_count':cue_count,'authored_cue_names':set(cue_names),'authored_cue_times':set(cue_times),
                 'categories':set(cats),'sources':set(),'controls':set()}
            self.animation_inventory[inv_key]=inv
        inv['last_seen_ms']=hm;inv['observations']+=1;inv['min_clock_s']=min(inv['min_clock_s'],round(clock,5));inv['max_clock_s']=max(inv['max_clock_s'],round(clock,5));inv['max_weight']=max(inv['max_weight'],round(weight,4))
        inv['graph_clip_ids'].update(graph_ids);inv['authored_cue_names'].update(cue_names);inv['authored_cue_times'].update(cue_times);inv['categories'].update(cats);inv['sources'].add(source);inv['controls'].add(hex(control))
        tl={'type':'animation_playback','ms':hm,'utc_ms':hu,'owner':owner,'asset_actor_hint':hint,'source':source,'clip_fingerprint':key,'clip_paths':names,'graph_clip_ids':graph_ids,'clock_s':round(clock,5),'duration_s':round(duration,5),'weight':round(weight,4),'control':hex(control),'binding':hex(binding),'skeleton':hex(rig) if rig else None,'rig_slot':slot,'rig_index':idx,'runtime_type':kind}
        self._timeline(tl)
        if changed:
            unresolved=not bool(names)
            display=names[0] if names else f'Unresolved animation · {str(key)[:12]}'
            if len(names)>1:display+=f'  (+{len(names)-1} matching paths)'
            details_text='\n'.join(names) if names else f'No descriptive resource path matched this runtime fingerprint.\nRuntime animation type: {kind}'
            details_text+=f"\n\nFingerprint: {key}\nGraph clip ID(s): {', '.join(graph_ids) or 'not indexed'}\nPlayback: {clock:.3f} / {duration:.3f} s\nWeight: {weight:.3f}\nAuthored cues: {cue_count}"
            if cue_names:details_text+='\nCue names: '+' | '.join(cue_names)
            if cue_times:details_text+='\nCue times: '+' | '.join(cue_times)
            row={'display':display,'actor':owner if owner=='Max' else hint,'evidence':source,'actor_hint':hint,'owner_status':owner,
                    'detail':detail_clip(names,cats),'routine':routine_clip(names),'kind':'animation','category':'animation',
                    'paths':names,'graph_ids':graph_ids,'clock_s':round(clock,5),'duration_s':round(duration,5),'weight':round(weight,4),
                    'fingerprint':key,'unresolved':unresolved,'host_ms':hm,'host_utc_ms':hu,'details_text':details_text}
            # Candidate transition marker for later OBS pre-roll work; not an engine-exact start time.
            if names:
                self.marker_writer.writerow([hm,hu,'first_observed_transition_candidate',' | '.join(names),key,' | '.join(graph_ids),
                    hex(control),round(duration,5),round(clock,5),round(weight,4),owner,hint,
                    ' | '.join(cue_names),' | '.join(cue_times)])
                self.marker_count+=1
            return row
        return None

    def readout_filter(self,row,identity,consecutive_count,threshold):
        hm=self.ms();hu=self.utc(hm)
        category=str(row.get('kind','unknown'))
        display=str(row.get('display',''))
        self.readout_filter_writer.writerow([hm,hu,category,str(identity),display,int(consecutive_count),int(threshold),'mute identity for remainder of session'])
        self.readout_filter_count+=1
        self.note('readout_noise_filter',category=category,identity=str(identity),display=display,
                  consecutive_count=int(consecutive_count),threshold=int(threshold),
                  policy='mute identity for remainder of session')

    def _event_label(self,e):
        t=e.get('type')
        if t=='game_event':return self.event_catalog.get('Game event',{}).get(str(e.get('name')),str(e.get('name','')))
        if t=='event_registration':return str(e.get('event_name',''))
        if t=='combat_move':return self.event_catalog.get('Combat ID',{}).get(str(e.get('move_id')),f"Combat ID {e.get('move_id')}")
        if t=='vehicle_telemetry':return self.event_catalog.get('Vehicle ID',{}).get(str(e.get('id')),f"Vehicle ID {e.get('id')}")
        if t=='graph_output':return self.event_catalog.get('Graph output',{}).get(str(e.get('name')),str(e.get('name','')))
        return str(e.get('name') or t or 'event')

    def event(self,e,host_ms=None,host_utc_ms=None):
        hm=self.ms() if host_ms is None else int(host_ms);hu=int(time.time()*1000) if host_utc_ms is None else int(host_utc_ms)
        agent_ms=e.get('agent_ms',e.get('ms'));agent_utc=e.get('utc_ms')
        typ=e.get('type','event');label=self._event_label(e);name=e.get('name','');ident=e.get('move_id',e.get('id',''));hit=e.get('hit_count','')
        channel={'game_event':'Game event','event_registration':'Event registration','combat_move':'Combat ID','vehicle_telemetry':'Vehicle ID','graph_output':'Graph output','weapon_signal_candidate':'Weapon candidate','camera_shake_candidate':'Camera candidate','parry_progress':'Parry progress','unblockable_icon':'Unblockable warning'}.get(typ,typ)
        details={k:v for k,v in e.items() if k not in ('type','name','move_id','id','hit_count','agent_ms','utc_ms','ms')}
        self.event_writer.writerow([hm,hu,agent_ms,agent_utc,typ,channel,name,label,ident,hit,e.get('caller_rva',''),e.get('thread_id',''),json.dumps(details,separators=(',',':'))])
        self.event_counts[typ]+=1
        is_noisy=noisy_event(e)
        if is_noisy:self.noisy_event_counts[(typ,str(name or typ))]+=1
        inv_key=(typ,str(name or label),str(ident))
        inv=self.event_inventory.get(inv_key)
        if inv is None:inv={'type':typ,'name':str(name or label),'id':str(ident),'label':label,'count':0,'first_ms':hm,'last_ms':hm,'caller_rvas':set()}
        inv['count']+=1;inv['last_ms']=hm
        if e.get('caller_rva'):inv['caller_rvas'].add(str(e['caller_rva']))
        self.event_inventory[inv_key]=inv
        row={'type':typ,'host_ms':hm,'host_utc_ms':hu,'agent_ms':agent_ms,'agent_utc_ms':agent_utc,'channel':channel,'name':name,'label':label,'id':ident,'hit_count':hit,'details':details}
        self._timeline(row)
        display=label if typ in ('combat_move','vehicle_telemetry','graph_output') else (name or label)
        if typ=='combat_move':display=f"Combat ID {ident} · {label}"
        elif typ=='vehicle_telemetry':display=f"Vehicle ID {ident} · {label}"
        elif typ=='game_event':display=f"Game event · {name}"
        elif typ=='event_registration':display=f"Registered · {e.get('event_name')} → {e.get('handler_name') or 'handler unresolved'}"
        elif typ=='graph_output':display=f"Graph · {name}"
        elif typ=='weapon_signal_candidate':display=f"Weapon candidate · {e.get('name')}"
        elif typ=='camera_shake_candidate':display='Camera shake candidate'
        elif typ=='parry_progress':display=f"Parry progress · {e.get('remaining')}"
        elif typ=='unblockable_icon':display='Unblockable warning'
        elif typ not in ('game_event','event_registration','combat_move','vehicle_telemetry','graph_output','weapon_signal_candidate','camera_shake_candidate','parry_progress','unblockable_icon'):display=f"{typ} · {label}"
        details_text=f"{channel}: {label}\nName: {name or '(none)'}\nID: {ident or '(none)'}\nCapture time: {hm} ms\nCaller RVA: {e.get('caller_rva','(unknown)')}\nDetails: {json.dumps(details,separators=(',',':'))}"
        return {'display':display,'actor':'Game signal','evidence':channel,'actor_hint':'','detail':False,'routine':False,'kind':'event','category':'event','noisy':is_noisy,'change':'','details_text':details_text}

    def rumble_row(self,e,host_ms=None,host_utc_ms=None):
        hm=self.ms() if host_ms is None else int(host_ms);hu=int(time.time()*1000) if host_utc_ms is None else int(host_utc_ms)
        agent_ms=e.get('agent_ms',e.get('ms'));agent_utc=e.get('utc_ms')
        left=int(e.get('left',0));right=int(e.get('right',0));change=e.get('change','change')
        self.rumble_writer.writerow([hm,hu,agent_ms,agent_utc,e.get('module',''),e.get('user_index',''),left,right,e.get('left_norm',left/65535),e.get('right_norm',right/65535),change,e.get('status',''),e.get('caller_rva',''),bool(e.get('known_native_callsite')),e.get('thread_id','')])
        self.rumble_rows.append({'host_ms':hm,'host_utc_ms':hu,'agent_ms':agent_ms,'agent_utc_ms':agent_utc,'user_index':e.get('user_index',0),'left':left,'right':right,'caller_rva':e.get('caller_rva',''),'thread_id':e.get('thread_id',''),'change':change,'status':e.get('status','')})
        self._timeline({'type':'native_rumble','host_ms':hm,'host_utc_ms':hu,'agent_ms':agent_ms,'agent_utc_ms':agent_utc,'left':left,'right':right,'left_norm':e.get('left_norm',left/65535),'right_norm':e.get('right_norm',right/65535),'change':change,'caller_rva':e.get('caller_rva',''),'known_native_callsite':bool(e.get('known_native_callsite')),'thread_id':e.get('thread_id',''),'status':e.get('status','')})
        return {'display':f"Native rumble · L {left/65535:.2f} / R {right/65535:.2f} · {change}",'actor':'Game native','evidence':e.get('caller_rva','XInputSetState'),'actor_hint':'','detail':False,'routine':False,'kind':'rumble','category':'rumble','change':change,'left':left,'right':right,
                'details_text':f"Native XInput output\nChange: {change}\nLeft motor: {left} ({left/65535:.3f})\nRight motor: {right} ({right/65535:.3f})\nCapture time: {hm} ms\nCaller RVA: {e.get('caller_rva','')}\nThread: {e.get('thread_id','')}\nReturn status: {e.get('status','')}"}

    def manual_note(self,text,label_type='Action'):
        hm=self.ms();hu=self.utc(hm);label_type=str(label_type or 'Action').strip() or 'Action';text=str(text).strip()
        row={'type':'manual_note','ms':hm,'utc_ms':hu,'label_type':label_type,'text':text}
        self.label_writer.writerow([hm,hu,label_type,text])
        self._timeline(row);self.event_writer.writerow([hm,hu,'',hu,'manual_note','Player note',text,f'{label_type}: {text}','','','','','{}'])
        return {'display':f'[{label_type.upper()}] {text}','actor':'Player note','evidence':'Manual timestamp','actor_hint':'','detail':False,'routine':False,'kind':'note','category':'event','label_type':label_type,'details_text':f"Timestamped observation\nType: {label_type}\nLabel: {text}\nCapture time: {hm} ms"}

    def _write_inventories(self):
        with (self.folder/'animation_inventory.csv').open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f);w.writerow(['asset_actor_hint','clip_fingerprint','clip_paths','graph_clip_ids','duration_s','first_seen_ms','last_seen_ms','observations','min_clock_s','max_clock_s','max_weight','categories','authored_cue_count','authored_cue_names','authored_cue_times','sources','control_count'])
            for inv in sorted(self.animation_inventory.values(),key=lambda x:x['first_seen_ms']):
                w.writerow([inv['asset_actor_hint'],inv['fingerprint'],' | '.join(inv['paths']),' | '.join(sorted(inv['graph_clip_ids'])),inv['duration_s'],inv['first_seen_ms'],inv['last_seen_ms'],inv['observations'],inv['min_clock_s'],inv['max_clock_s'],inv['max_weight'],' | '.join(sorted(inv['categories'])),inv['authored_cue_count'],' | '.join(sorted(inv['authored_cue_names'])),' | '.join(sorted(inv['authored_cue_times'])),' | '.join(sorted(inv['sources'])),len(inv['controls'])])
        with (self.folder/'unresolved_animation_inventory.csv').open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f);w.writerow(['clip_fingerprint','duration_s','first_seen_ms','last_seen_ms','observations','min_clock_s','max_clock_s','sources','control_count'])
            for inv in sorted((v for v in self.animation_inventory.values() if not v['paths']),key=lambda x:x['first_seen_ms']):
                w.writerow([inv['fingerprint'],inv['duration_s'],inv['first_seen_ms'],inv['last_seen_ms'],inv['observations'],inv['min_clock_s'],inv['max_clock_s'],' | '.join(sorted(inv['sources'])),len(inv['controls'])])
        with (self.folder/'event_inventory.csv').open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f);w.writerow(['type','name','id','label','count','first_ms','last_ms','caller_rvas'])
            for inv in sorted(self.event_inventory.values(),key=lambda x:x['first_ms']):
                w.writerow([inv['type'],inv['name'],inv['id'],inv['label'],inv['count'],inv['first_ms'],inv['last_ms'],' | '.join(sorted(inv['caller_rvas']))])

    def finish(self,metrics):
        if isinstance(self.folder,Discard):return None
        for f in (self.file,self.pending,self.vehicle,self.events,self.rumble,self.labels,self.markers,self.readout_filters,self.timeline,self.log):
            try:f.flush();f.close()
            except Exception:pass
        self._write_inventories()
        # Convert raw XInput changes into episodes. All individual changes remain in native_rumble.csv.
        active={};episodes=[]
        for r in self.rumble_rows:
            key=(r['user_index'],r['caller_rva'],r['thread_id']);nonzero=bool(r['left'] or r['right']);cur=active.get(key)
            if nonzero:
                if cur is None:active[key]={'start':r,'end':r,'peak_left':r['left'],'peak_right':r['right'],'updates':1}
                else:cur['end']=r;cur['peak_left']=max(cur['peak_left'],r['left']);cur['peak_right']=max(cur['peak_right'],r['right']);cur['updates']+=1
            elif cur is not None:episodes.append((key,cur,r,True));active.pop(key,None)
        for key,cur in active.items():episodes.append((key,cur,cur['end'],False))
        with (self.folder/'native_rumble_effects.csv').open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f);w.writerow(['user_index','caller_rva','thread_id','start_host_ms','end_host_ms','start_agent_ms','end_agent_ms','duration_ms','peak_left','peak_right','update_count','closed_by_zero','known_native_callsite'])
            for key,cur,end,closed in episodes:
                st=cur['start'];en=end;st_agent=st['agent_ms'] if st['agent_ms'] is not None else st['host_ms'];en_agent=en['agent_ms'] if en['agent_ms'] is not None else en['host_ms']
                w.writerow([key[0],key[1],key[2],st['host_ms'],en['host_ms'],st_agent,en_agent,max(0,en_agent-st_agent),cur['peak_left'],cur['peak_right'],cur['updates'],closed,key[1]=='0x28d41ac'])
        unresolved_fps={k for k,v in self.animation_inventory.items() if not v['paths']}
        out={**metrics,'unique_max_asset_fingerprints':len(self.unique),'unique_chumbucket_asset_fingerprints':len(self.unique_chum),
             'animation_observations':sum(self.counts.values()),'animation_observations_by_owner_source':{' / '.join(k):v for k,v in self.counts.items()},
             'animation_inventory_rows':len(self.animation_inventory),'unresolved_animation_fingerprints':len(unresolved_fps),
             'identified_animation_markers':self.marker_count,'readout_filter_identities':self.readout_filter_count,'event_counts':dict(self.event_counts),
             'noisy_event_counts':{f'{k[0]}:{k[1]}':v for k,v in self.noisy_event_counts.items()},'event_inventory_rows':len(self.event_inventory),
             'native_rumble_changes':len(self.rumble_rows),'native_rumble_episodes':len(episodes),
             'indexed_max_paths':sum(1 for p in self.paths.values() if p.get('actor_scope')=='Max asset candidate'),
             'indexed_chumbucket_paths':sum(1 for p in self.paths.values() if p.get('actor_scope')=='Chumbucket asset candidate')}
        (self.folder/'summary.json').write_text(json.dumps(out,indent=2),encoding='utf8')
        target=self.folder.with_suffix('.zip')
        with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for f in self.folder.iterdir():
                if f.is_file():z.write(f,f.name)
        return target
