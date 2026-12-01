"""Deterministic isolated previews of the shared release effects."""
from fifth_gear import FifthGearTexture, BurnoutRelease, FIFTH_GEAR_REVISION, burnout_levels
from intensity_settings import scale_custom,scale_vehicle
DURATION=32.0
STEP=.01
ZERO=(0,0,0,0)

def build_preview(preset,kind='fifth'):
    texture=FifthGearTexture(4 if kind=='fourth' else 5);burn=BurnoutRelease();rows=[]
    for i in range(round(DURATION/STEP)):
        t=i*STEP
        if kind=='burnout':
            if t<3 or 3.65<=t<5.4 or 7<=t<9:
                age=t-(0 if t<3 else 3.65 if t<5.4 else 7)
                values=burnout_levels(age);burn.active(values)
            else:burn.release(t);values=burn.value(t)
        elif t<8 or 9<=t<26 or t>=27.5:
            start=0 if t<8 else 9 if t<26 else 27.5
            level=min(45 if kind=='fourth' else 80,round(120*(t-start)))
            out=texture.apply(t,STEP,level,level,True,preset,in_fifth=True);values=(0,out,0,0)
        else:
            if 26<=t<27.5:texture.observe_first(t,min(.8,.35+(t-26)*.5),True)
            else:texture.observe_first(t,0,False)
            texture.apply(t,STEP,0,0,False,preset,in_fifth=False);values=ZERO
        rows.append((t,values))
    return tuple(rows)

def preview_at(rows,elapsed,custom_intensity,vehicle_intensity='default'):
    if not 0<=elapsed<DURATION:return ZERO
    return scale_vehicle(scale_custom(rows[min(len(rows)-1,int(elapsed/STEP))][1],custom_intensity),vehicle_intensity)

def phase_at(elapsed,kind='fifth'):
    if kind=='burnout':return 'Burnout — active' if elapsed<3 or 3.65<=elapsed<5.4 or 7<=elapsed<9 else 'Burnout — release / silence'
    if elapsed<8:return 'First gear episode — full climb and settle'
    if elapsed<9:return 'Other gear — omitted from isolated preview'
    if elapsed<26:return 'Repeat episode — quiet climb and decay'
    if elapsed<27.5:return 'Confirmed first-gear climb — omitted from preview'
    return 'Full climb after first-gear reset'

def legacy_vehicle_tracks(data):
    return any(r.get('driving') and r.get('replay',{}).get('fifth_gear_revision')!=FIFTH_GEAR_REVISION for r in (data or {}).get('replay_frames',[]))
