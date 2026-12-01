"""Reprocess the confirmed vehicle demonstration; never overwrite source capture.
Uses recorded RPM and gear; overlays are estimated where original capture lacks layers.
The original commanded track is retained as historical hardware commands.
"""
import sys,json,hashlib,copy,argparse
from pathlib import Path
if __name__=='__main__':
    shared=Path(__file__).resolve().parent.parent/'Arbiter'
    sys.path.insert(0,str(shared if shared.is_dir() else Path(__file__).resolve().parent/'replay_core'))
from fifth_gear import FifthGearTexture,BurnoutRelease,FIFTH_GEAR_REVISION
from intensity_settings import FIFTH_OPTIONS
from replay import recompute
from MadMax_HapticArbiter_Capture import overlay

CONFIRMED=((14.812,16.395),(17.572,19.584),(36.247,37.132))

def reconstruct(data, intervals=CONFIRMED):
    if data.get('replay_schema')!=3 or len(data['frames'])!=len(data['replay_frames']):raise ValueError('Complete schema 3 capture required')
    if data.get('reconstruction'):raise ValueError('Use the original capture, not a reconstructed copy')
    d=copy.deepcopy(data); fourth=FifthGearTexture(4);fifth=FifthGearTexture();burn=BurnoutRelease()
    old_peak=None;prior_gear=None;prior_t=None;was_driving=False;active_interval=None
    stats={'gear4_frames':0,'gear5_frames':0,'burnout_tail_frames':0,'ambiguous_gear_frames_preserved':0,'first_climb_resets':0,'burnout_tails':0}
    for f,r in zip(d['frames'],d['replay_frames']):
        t=f[0]/1000; dt=.016 if prior_t is None else max(0,min(.12,t-prior_t));prior_t=t
        x=r['replay'];driving=r['driving'];gear=x['gear'];level=max(0,min(80,x['rpm_level']));rpm=x['rpm'];lt,rt=f[5];old=x['vehicle'];ready=r['ready']
        if not driving or not ready:
            fourth.reset();fifth.reset();burn.clear();old_peak=None;prior_gear=None;was_driving=False;active_interval=None
            continue
        if not was_driving:
            fourth.reset();fifth.reset();burn.clear();old_peak=None;prior_gear=None
        was_driving=True
        # Ground contact and freshness weren't stored: first-gear reset is inferred
        # only with forward input, positive recorded RPM band and a real recorded rise.
        valid_first=gear==1 and rt is not None and lt is not None and rt>=45 and lt<95 and level>0 and any(old['default'])
        available=fifth.high_available
        for texture in (fourth,fifth):texture.observe_first(t,rpm,valid_first)
        if not available and fifth.high_available:stats['first_climb_resets']+=1
        # A zero RPM layer preserves shifts, airborne silence and other discrete effects.
        eligible=gear in (4,5) and level>0 and any(any(v) for v in old.values())
        fourth.apply(t,dt,max(0,round(level)-5),level,eligible and gear==4,in_fifth=gear in (4,None))
        fifth.apply(t,dt,round(level),level,eligible and gear==5,in_fifth=gear in (5,None))
        if gear!=5 or not eligible or level<73:old_peak=None
        if gear==5 and eligible and level>=77 and old_peak is None:old_peak=t
        if eligible:
            if gear==4:expected={'default':round(level),'intense':round(level)};texture=fourth
            else:
                blend=FifthGearTexture.smooth((t-old_peak)/.6) if old_peak is not None else 0
                expected={'default':round(round(level)+(20-round(level))*blend),'intense':round(round(level)+(65-round(level))*blend)};texture=fifth
            # In the old engine, ordinary traversal is on RT only. Separate the
            # remaining headroom contribution from the two old reference tracks.
            # If the tracks don't support this decomposition, preserve that frame.
            residual=[]
            for k,b in expected.items():
                y=old[k][1]
                if y>=b-2:residual.append(max(0,min(100,100*(y-b)/max(1,100-b))))
            consistent=len(residual)==2 and abs(residual[0]-residual[1])<=8
            if consistent:
                extra=round(sum(residual)/2)
                for k in FIFTH_OPTIONS:
                    v=list(old[k]);v[1]=overlay((texture.values[k],),(extra,))[0];old[k]=v
                stats[f'gear{gear}_frames']+=1
            else:stats['ambiguous_gear_frames_preserved']+=1
        # User-confirmed intervals identify the sustained full burnout. Preserve
        # active recorded motor tracks; tail begins on the first recorded frame after release.
        interval=next((i for i,(a,b) in enumerate(intervals) if a-.001<=t<b-.001),None)
        if interval is not None:
            if active_interval!=interval:burn.clear()
            v=old['default']
            if min(v)>=50:burn.active(v)
            active_interval=interval
        else:
            if active_interval is not None:
                burn.release(t);stats['burnout_tails']+=int(burn.start is not None);active_interval=None
            tail=burn.value(t)
            if any(tail):
                for k in FIFTH_OPTIONS:old[k]=list(overlay(old[k],tail))
                stats['burnout_tail_frames']+=1
        x['fifth_gear_revision']=FIFTH_GEAR_REVISION
        x['vehicle_claim']=bool(x['vehicle_claim'] or any(old[r['settings']['fifth_gear_intensity']]))
        r['settings'].setdefault('vehicle_intensity','default')
        _,custom,hybrid=recompute(r,r['settings']);f[2]=list(custom);f[3]=list(hybrid)
        prior_gear=gear
    d['reconstruction']={'revision':FIFTH_GEAR_REVISION,'method':'recorded gear/RPM and user-confirmed burnout boundaries; inferred first-gear reset and remaining RT layer; ambiguous frames preserved','burnout_intervals_seconds':[list(x) for x in intervals],'statistics':stats,'commanded_track':'Original captured hardware commands, NOT reconstructed','native_track':'Original unchanged','limitations':'Missing contact/freshness/layer telemetry. Approximate reconstruction, not a new physical recording.'}
    return d

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('original',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    if a.original.resolve()==a.output.resolve():p.error('Do not overwrite original')
    b=a.original.read_bytes();d=reconstruct(json.loads(b));d['reconstruction']['source_sha256']=hashlib.sha256(b).hexdigest();a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(d,separators=(',',':')),encoding='utf-8');print(json.dumps(d['reconstruction'],indent=2))
if __name__=='__main__':main()
