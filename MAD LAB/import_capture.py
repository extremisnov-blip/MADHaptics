"""Convert Capture Edition v2 raw logs to a portable per-video timeline. No game dependencies."""
import argparse, bisect, json, math, pathlib, statistics
TRACKS=('native','custom','hybrid','commanded')

def read_records(path):
    with open(path,encoding='utf-8-sig') as f:
        for line in f:
            if line.strip(): yield json.loads(line)

def obs_takes(records):
    takes=[]; current=None
    for r in records:
        if r['type']=='obs_event' and r.get('event')=='RecordStateChanged':
            d=r['data']; state=d['outputState']
            if state.endswith('_STARTED'):
                current={'name':pathlib.PureWindowsPath(d.get('outputPath') or '').name,'path':d.get('outputPath'),'start':r['t_us'],'end':None,'paused':False};takes.append(current)
            elif state.endswith('_PAUSED') and current:current['paused']=True
            elif state.endswith('_STOPPING') and current:current['end']=r['t_us']
            elif state.endswith('_STOPPED') and current:
                current['end']=current['end'] or r['t_us']
                if d.get('outputPath'):current['path']=d['outputPath'];current['name']=pathlib.PureWindowsPath(d['outputPath']).name
                current=None
    return takes

def convert(haptics,obs,video_name,start=0,end=None,label=None,offset_ms=0):
    video_name=pathlib.PureWindowsPath(str(video_name)).name
    records=list(read_records(obs));takes=obs_takes(records)
    matches=[t for t in takes if t['name'].casefold()==video_name.casefold()]
    if len(matches)!=1:raise ValueError('Need exactly one matching OBS take. Available: '+str([x['name'] for x in takes]))
    t=matches[0]
    if t['end'] is None or t['paused']:raise ValueError('Incomplete or paused take: prototype importer does not infer pause alignment.')
    anchors=[r for r in records if r['type']=='obs_status' and r['active'] and t['start']<=r['t_us']<=t['end']]
    if len(anchors)<3 or any(r['paused'] for r in anchors):raise ValueError('Missing reliable anchors or paused recording.')
    offsets=[r['mid_us']-1000*r['duration_ms'] for r in anchors if r['duration_ms']>0]
    origin=statistics.median(offsets)+1000*offset_ms
    duration=max(0,(t['end']-origin)/1e6)
    end=duration if end is None else end
    if not (0<=start<end<=duration+.5):raise ValueError('Invalid trim bounds')
    frames=[]; replay_frames=[]; prior=None; prior_replay=None; header=None; complete=True; last_seq=None; last_time=None
    for r in read_records(haptics):
        if r['type']=='capture_start':header=r
        if r['type']!='frame':continue
        if not header or header.get('motor_order')!=['lt','rt','left_body','right_body']:raise ValueError('Unsupported capture motor order')
        sec=(r['t_us']-origin)/1e6
        vals=[r[k] for k in TRACKS]
        if any(len(v)!=4 or any(not isinstance(x,(int,float)) or not math.isfinite(x) or not 0<=x<=100 for x in v) for v in vals):raise ValueError('Invalid motor sample')
        frame=[round((sec-start)*1000,3),*vals,r['pressure'],r['owner'],r['driving'],r['ready']]
        rep={k:r.get(k) for k in ('ready','driving','settings','replay')}
        if sec<start:prior=frame;prior_replay=rep;last_seq=r.get('seq');last_time=r['t_us'];continue
        if sec>end:break
        if header.get('schema')==3:
            if not isinstance(rep['replay'],dict) or not isinstance(rep['settings'],dict) or (last_seq is not None and r.get('seq')!=last_seq+1) or (last_time is not None and r['t_us']-last_time>100000):complete=False
        last_seq=r.get('seq');last_time=r['t_us']
        frames.append(frame);replay_frames.append(rep)
    if prior is not None and prior[0]>=-100:frames.insert(0,[0,*prior[1:]]);replay_frames.insert(0,prior_replay)
    if not frames:raise ValueError('No frames in requested interval')
    if any(b[0]<a[0] for a,b in zip(frames,frames[1:])):raise ValueError('Nonmonotonic timeline')
    result={'schema':'hfmdk.timeline.v1','title':label or pathlib.Path(video_name).stem,'game':'Mad Max','video_original':video_name,'duration_ms':round((end-start)*1000,3),'video_start_ms':round(start*1000,3),'motor_order':['lt','rt','left_body','right_body'],'frame_fields':['ms','native','custom','hybrid','commanded','pressure','owner','driving','ready'],'sync':{'method':'median OBS monotonic timecode anchor','anchors':len(offsets),'origin_us':origin,'offset_ms':offset_ms,'anchor_span_ms':round((max(offsets)-min(offsets))/1000,3),'verified_against_video':False},'frames':frames}
    if header.get('schema')==3 and complete and frames[0][0]<=100 and frames[-1][0]>=result['duration_ms']-100 and all(isinstance(r.get('replay'),dict) and isinstance(r.get('settings'),dict) for r in replay_frames):
        result.update(replay_schema=3,replay_frames=replay_frames)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('haptics');p.add_argument('obs');p.add_argument('video',help='Original OBS filename, even if media is not present');p.add_argument('--output',required=True);p.add_argument('--title');p.add_argument('--start',type=float,default=0);p.add_argument('--end',type=float);p.add_argument('--offset-ms',type=float,default=0);a=p.parse_args();d=convert(a.haptics,a.obs,a.video,a.start,a.end,a.title,a.offset_ms);path=pathlib.Path(a.output);path.write_text(json.dumps(d,separators=(',',':')),encoding='utf-8');print(f'{len(d["frames"])} samples, {d["duration_ms"]/1000:.3f}s -> {path}')
if __name__=='__main__':main()
