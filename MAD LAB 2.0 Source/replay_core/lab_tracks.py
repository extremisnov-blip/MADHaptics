"""Stream authored frames without ever opening the game or controller."""
import json,gzip,statistics,sys
from pathlib import Path

def segments(meta):
    parts=meta['segments'];cursor=0.;warnings=meta['warnings'].copy()
    if meta['lost']:warnings.append('Capture queue overflow')
    if meta['channels']!=4 or meta['mode']=='adapt':warnings.append('Two-motor recording, use four channels for master')
    for i,s in enumerate(parts):
        start,end=s['start'],s['end']
        duration=(end-start)*1000
        anchors=[(t,d) for t,d,rtt in s['anchors'] if start<=t<=end and rtt<40000]
        offsets=[d-(t-start)*1000 for t,d in anchors]
        origin=statistics.median(offsets) if offsets else cursor
        if len(offsets)<2:warnings.append(f'Cut {i+1}: limited OBS timing anchors')
        if offsets and max(offsets)-min(offsets)>80:warnings.append(f'Cut {i+1}: unstable OBS timing')
        if abs(origin-cursor)>120:
            warnings.append(f'Cut {i+1}: OBS clock discontinuity, using elapsed time')
            origin=cursor
        if s['frames']==0:warnings.append(f'Cut {i+1}: no frames')
        edge=s.get('paused_ms')
        predicted=origin+duration
        if edge is None or abs(edge-predicted)>100:edge=predicted
        s.update(begin_ms=round(cursor,3),origin_ms=origin,end_ms=round(max(cursor,edge),3))
        cursor=s['end_ms']
    return parts,cursor,warnings

def custom_frames(meta,settings,adapt=False):
    from Replay import simulation
    from settings_panel import read_profile
    p=read_profile(settings)
    p.update(experimental='off',output='adapt' if adapt else 'normal')
    from experimental_output import Driving
    drive=Driving(p)
    r=None;idx=-1;last=0.;held=[0]*4
    def render(i,s,inputs,f):
        nonlocal r,idx,last,held
        if idx!=i:
            drive.reset();idx=i;last=0.;held=[0]*4
            t=s['start']
            r=simulation(dict(meta,settings=p,start=t,channels=2 if adapt else 4,mode=p['output']))
            if f['position']!='unknown':r.engine._position(f['position'],t,'telemetry')
            if f.get('gear') is not None and r.engine.drive.driving:
                r.engine.drive.gear=f['gear']
            r.engine.native(*s['native'],t)
            if s['pad']:r.accept_pad(s['pad'],t)
        tick=False
        for x in inputs:
            k=x['kind'];t=x['t']
            if k=='event':r.dispatch(x['row'],t,x['now'],x['wall'])
            elif k=='tick':r.engine.tick(t);tick=True
            elif k=='pad':r.accept_pad(x['state'],t)
            elif k=='pad_error':r.engine.b_down=None;r.engine.side_hold=False;r.engine.drink_input(None,t)
        if not tick:r.engine.tick(f['t'])
        prev=last;last=r.capture_frame(f['t'],last);v=r.guard.frame
        if last!=prev:held=list(v['requested'])
        # Signed percentages only. Negative denotes adaptive resistance.
        adaptive=drive.frame(r.engine,f['t'],v['requested'],lambda x,res=False:round(-x if res else x),0) if not adapt else (0,0)
        return dict(f,adaptive=adaptive,**{k:v[k] for k in ('requested','custom','owner','effects')},held=held)
    return render

def finish(path,settings=None,adapt=False,forces=None):
    path=Path(path)
    meta=json.loads((path/'metadata.json').read_text(encoding='utf8'))
    parts,duration,warnings=segments(meta)
    render=custom_frames(meta,settings,adapt) if settings is not None else None
    name='Custom' if render else 'Intended'
    track=path/(name+'.haptics.json')
    title=Path(meta['video']).stem or path.name
    info=dict(schema='hfmdk.timeline.v1',title=title,game='Mad Max',video_original=meta['video'],
              duration_ms=duration,video_start_ms=0,motor_order=['lt','rt','left_body','right_body'],
              frame_fields=['ms','native','custom','hybrid','commanded','pressure','owner','driving','ready'],
              sync=dict(method='per-segment OBS duration anchors',offset_ms=0,verified_against_video=False))
    report=dict(schema='madlab.set/1',category=meta.get('category',''),video=meta['video'],duration_ms=duration,track=track.name,
                cuts=[{k:s[k] for k in ('begin_ms','end_ms','frames')} for s in parts],
                markers=[],warnings=warnings)
    prev=-1.;count=0;health=None;prior=-1;gap=0
    temp=track.with_suffix('.partial')
    with gzip.open(path/'source.jsonl.gz','rt',encoding='utf8') as rows,temp.open('w',encoding='utf8') as out:
        out.write(json.dumps(info,ensure_ascii=False)[:-1]+',"frames":[')
        for line in rows:
            b=json.loads(line);i=b['segment'];s=parts[i];f=b['frame']
            if render:f=render(i,s,b['inputs'],f)
            def at(t):
                return round(min(s['end_ms'],max(s['begin_ms'],s['origin_ms']+(t-s['start'])*1000)),3)
            ms=at(f['t'])
            if i==prior:gap=max(gap,ms-prev)
            prior=i
            if 'health' in f:
                if health is not None and any(v>p for v,p in zip(f['health'],health)):
                    if 'Gameplay data lost or stale' not in warnings:warnings.append('Gameplay data lost or stale')
                health=f['health']
            for x in b['inputs']:
                if x['kind']=='marker':report['markers'].append(dict(ms=at(x['t']),label=x['label']))
                if x['kind']=='pad_error' and 'Pad disconnected' not in warnings:warnings.append('Pad disconnected')
            if ms<=prev or ms>=s['end_ms']:continue
            prev=ms
            if forces is not None:forces.append(f['adaptive'])
            pad=f['controller']
            native=[0,0]+[round(v*100/65535) for v in f['native_u16']]
            row=[ms,native,f['custom'],f['requested'],f['held'],[pad.get('lt') or 0,pad.get('rt') or 0],
                 f['owner'],f.get('driving',f['position']=='driver'),True]
            if count:out.write(',')
            out.write(json.dumps(row,separators=(',',':'),ensure_ascii=False))
            count+=1
        if count:
            out.write(','+json.dumps([duration,*([[0]*4]*4),[0,0],'end',False,False]))
        else:warnings.append('No usable frames')
        out.write(']}')
    temp.replace(track)
    if gap>100:warnings.append('Gap over 100 ms')
    report.update(frames=count,max_gap_ms=round(gap,3))
    dest=path/('Custom.report.json' if render else 'Set.json')
    dest.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    return report

if __name__=='__main__':
    if len(sys.argv)<2:raise SystemExit('Pass the Take folder and optionally an Arbiter settings JSON.')
    print(finish(Path(sys.argv[1].strip('"')),json.loads(Path(sys.argv[2]).read_text(encoding='utf-8-sig')) if len(sys.argv)>2 else None))
