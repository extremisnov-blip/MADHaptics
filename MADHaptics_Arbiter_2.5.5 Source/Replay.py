"""No Frida session, controller, or hardware writes. Stream one session at a time."""
import gzip,json,csv,queue,sys,itertools,math
from collections import Counter
from pathlib import Path
from capture_stream import SCHEMA,ORDER,folder
from FinalTest import Runtime,Lab

class Echo:
    def write(self,requested):return tuple(requested)
    def send(self,kind,**data):
        if kind=='frame':self.frame=data

def simulation(header):
    d=header['settings']
    r=Runtime(queue.Queue(),d['native'],d['evade'])
    r.engine.configure(d)
    r.engine.hardware_channels=header['channels']
    if d.get('experimental','off')!='off':r.engine.cfg['output']='normal'
    if header['mode']!=r.engine.output_mode():raise ValueError('Output mode mismatch')
    r.engine.set_basic(d['basic'])
    r.drink_key=header['drink']
    r.armed_at=r.start_at=header['start']
    r.lab=Lab()
    r.lab.stealth.enabled=False
    r.lab.crate_enabled=False
    r.lab.food.offsets=r.engine.food_offsets.copy()
    r.lab.food.plan=r.engine.food_plan
    r.lab.food_enabled=r.engine.food_enabled
    r.lab.reload_enabled=r.engine.reload_enabled
    r.guard=r.capture=Echo()
    return r

def check(path,track=None,candidate=None):
    counts=Counter();events=Counter();effects=Counter();owners=Counter();markers=[]
    issues=[];examples=[];diff=Counter();peaks=[0]*4
    health={};clips=Counter();first={};native=[0,0]
    last_held=[0]*4;last=0.;tick=None;end=None;header=None;previous=None;gap=0.
    if track:
        writer=csv.writer(track)
        writer.writerow(['seq','ms','owner','write','native_L_u16','native_R_u16']+[prefix+'_'+k for prefix in ('requested','held','custom','layer') for k in ORDER])
    if candidate is not None:candidate=iter(csv.DictReader(candidate))
    with gzip.open(path,'rt',encoding='utf8') as f:
        for seq,line in enumerate(f,1):
            row=json.loads(line)
            if end or row['seq']!=seq:raise ValueError('Sequence gap or trailing data at '+str(seq))
            k=row['kind'];counts[k]+=1
            if seq==1:
                if k!='header' or row['schema']!=SCHEMA or row['order']!=ORDER:raise ValueError('Wrong format')
                header=row;r=simulation(header)
                continue
            if k=='event':
                if tick is not None:raise ValueError('Event inside tick')
                events[row['row']['type']]+=1
                event=row['row']
                if event['type']=='native_request':native=[event.get('left',0),event.get('right',0)]
                if event['type']=='animation_playback':
                    for clip in event.get('clip_paths') or ():
                        name=str(clip).replace(chr(92),'/').split('/')[-1]
                        clips[name]+=1
                        first.setdefault(name,round(1000*(row['t']-header['start'])))
                r.dispatch(row['row'],row['t'],row['now'],row['wall'])
            elif k=='marker':markers.append(round((row['t']-header['start'])*1000))
            elif k=='tick':
                if tick is not None or (previous is not None and row['t']<previous):raise ValueError('Invalid tick')
                tick=row['t'];r.engine.tick(tick)
            elif k=='pad':
                if tick!=row['t']:raise ValueError('Pad outside tick')
                r.accept_pad(row['state'],tick)
            elif k=='pad_error':
                issues.append('Controller input failed')
                r.engine.b_down=None;r.engine.side_hold=False;r.engine.drink_input(None,row['t'])
            elif k=='frame':
                if tick is None or tick!=row['t']:raise ValueError('Frame/tick mismatch')
                ms=round(1000*(tick-header['start']),3)
                if previous is not None:gap=max(gap,tick-previous)
                previous=tick;tick=None
                effects.update(row['effects']);owners[row['owner']]+=1
                counts['writes']+=int(row['wrote'])
                counts['active']+=int(any(row['requested']))
                peaks=list(map(max,peaks,row['requested']))
                last=r.capture_frame(row['t'],last)
                replay=r.guard.frame
                for field in ('requested','custom','claim','layer','owner','position','effects','wrote'):
                    v=replay[field]
                    if isinstance(v,tuple):v=list(v)
                    if v!=row[field]:
                        diff[field]+=1
                        if len(examples)<20:examples.append([seq,ms,field,row[field],v])
                if not row['wrote'] and tuple(row['held'])!=tuple(last_held):diff['held_without_write']+=1
                last_held=row['held']
                if candidate is not None:
                    other=next(candidate,None)
                    if not other or int(other['seq'])!=seq:raise ValueError('Missing or misaligned candidate frame '+str(seq))
                    actual=[float(other['requested_'+key]) for key in ORDER]
                    if not all(math.isfinite(v) for v in actual):raise ValueError('Non-finite candidate command')
                    if actual!=row['requested']:
                        diff['candidate']+=1
                        if len(examples)<20:examples.append([seq,ms,'candidate',row['requested'],actual])
                if track:writer.writerow([seq,ms,row['owner'],int(row['wrote'])]+native+list(itertools.chain.from_iterable(row[key] for key in ('requested','held','custom','layer'))))
                # A hardware backend may clamp commands. Re-use its acknowledgement only
                # after comparing this tick, to model the next write decision.
                if row['wrote']:r.last_output=tuple(row['held'])
            elif k=='health':health=row
            elif k=='end':end=row
            else:raise ValueError('Unknown record '+k)
    if not end or tick is not None or not counts['frame']:raise ValueError('Missing end or incomplete frames')
    if candidate is not None and next(candidate,None) is not None:raise ValueError('Extra candidate frames')
    if end['error'] or end['drops'] or end['lost']:issues.append('Runtime or capture losses — see end record')
    if any(health.get(k) for k in ('agent_lost','host_lost','audio_lost','stale_vehicle')):issues.append('Reader losses or stale vehicle events')
    if gap>.10:issues.append('Tick gap above 100 ms')
    if not counts['active'] or not events:issues.append('No gameplay events or no motor activity')
    if header['settings'].get('experimental','off')!='off':issues.append('Experimental hardware — device-specific output is outside replay')
    if not counts['pad']:issues.append('No controller input samples')
    return dict(result='MISMATCH' if diff else 'REVIEW' if issues else 'PASS',issues=issues,
        seconds=round(previous-header['start'],3),max_tick_gap_ms=round(gap*1000,2),counts=counts,
        events=events,peak_percent=peaks,owners=owners,effect_frame_counts=effects,markers_ms=markers,
        differences=diff,examples=examples,end=end,health=health,clip_samples=clips,first_clip_ms=first)

def report(path,export=False,other=None):
    from contextlib import ExitStack
    path=Path(path)
    base=path.with_suffix('').with_suffix('')
    with ExitStack() as stack:
        track=stack.enter_context(open(str(base)+'.madlab.csv','w',encoding='utf8',newline='')) if export else None
        candidate=stack.enter_context(open(other,encoding='utf-8-sig',newline='')) if other else None
        result=check(path,track,candidate)
    target=Path(str(base)+('.comparison.json' if other else '.report.json'))
    target.write_text(json.dumps(result,indent=2),encoding='utf8')
    return result

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('recording',nargs='?',type=Path)
    parser.add_argument('--csv',action='store_true')
    parser.add_argument('--compare',type=Path)
    args=parser.parse_args()
    path=args.recording or max(folder().glob('Arbiter_*.jsonl.gz'),key=lambda p:p.stat().st_mtime,default=None)
    if not path:sys.exit('No complete recording found.')
    print(path)
    try:result=report(path,args.csv,args.compare)
    except Exception as e:sys.exit('Unable to verify: '+str(e))
    print(result['result'],result['seconds'],'seconds',result['counts']['frame'],'frames',dict(result['differences']),result['issues'])
    sys.exit(0 if result['result']=='PASS' else 1)
