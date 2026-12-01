"""LAB playback policy: use exact replay when possible, recorded tracks otherwise."""
from bisect import bisect_right
from timeline import ZERO, TRACK
from replay import recompute


def replay_available(data, rejected=False):
    return bool(data and data.get('replay_schema')==3 and data.get('replay_frames') and not rejected)


def playback_levels(data, sample, lookup_ms, mode, lab_active, settings, rejected=False):
    """Return (levels, error). Off and invalid/stale samples always stay silent."""
    if sample is None or mode not in TRACK:return ZERO,None
    recorded=sample[TRACK[mode]]
    if not lab_active or not replay_available(data,rejected):return recorded,None
    try:
        i=bisect_right(data['_times'],lookup_ms)-1
        if i<0:raise ValueError('Missing matching replay frame')
        return recompute(data['replay_frames'][i],settings)[2],None
    except (KeyError,TypeError,ValueError,IndexError,AttributeError,OverflowError) as exc:
        # Never manufacture a new effect from an incomplete replay. The validated
        # recorded track remains available, including its intentional silence.
        return recorded,str(exc) or type(exc).__name__
