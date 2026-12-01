"""Recompute tracks from a complete frame using the live Arbiter mixer."""
import math
from intensity_settings import validate,scale_custom,OPTIONS
from MadMax_HapticArbiter_Capture import HapticArbiter,combat_frame
ZERO=(0,0,0,0)
def motors(values):
    if not isinstance(values,(tuple,list)) or len(values)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=100 for v in values):raise ValueError('Invalid replay motor sample')
    return tuple(values)
def recompute(frame,settings):
    if not frame.get('ready'):return ZERO,ZERO,ZERO
    s=validate({'schema':1,**settings});x=frame['replay'];driving=frame['driving']
    a=HapticArbiter(origin_proxy=x['origin_proxy'],**s);a.driving=driving;a.native=motors(x['native']);a.native_at=0.;a.status_at=0.;a.live=True;a.count=1;a.origin.state=x['origin_state'];a.proxy_scope=x['proxy_scope'];a.ready_body_passthrough=x['ready_body']
    if driving:
        custom=motors(x['vehicle'][s['fifth_gear_intensity']]);claim=bool(x['vehicle_claim'] or any(custom))
    else:
        raw,label,peak,cue,red=x['combat_inputs'];raw=motors(raw)
        if type(peak) not in (int,float) or not 0<=peak<=100 or type(cue) not in (int,float) or not 0<=cue<=100:raise ValueError('Invalid combat replay inputs')
        custom=combat_frame(raw,label,peak,cue,red,s['combat_intensity'],s['telegraph_intensity']) if x['combat_enabled'] else ZERO
        claim=bool(any(custom) or x['pulse'])
    normal=s['telegraph_intensity']!='off' and x['normal']
    a.icon_body_claim=x['combat_origin_claim'] if normal and x['normal_overlay'] else None
    a.telegraph_reserved=normal or x['red'] or x['ready_body']
    return a.native,motors(a.custom_levels(custom)),motors(a.hybrid(0.,custom,claim)[0])
