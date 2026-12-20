"""Combat cue lookup and four-channel motor envelopes for Refinement 07."""
import re

# The same marker may be repeated for mirrored clips and kill branches.
# It is attached to an ACT_HIT entry, not a standalone timestamp.
_HIT = re.compile(
    r'(\d+(?:\.\d+)?)s:\s*(?:ACT_HIT_COUNTER_FORWARD(?:_KILL)?\s*\|\s*)?'
    r'(MaxPerfectCounterLimbBreak|MaxCounterReversalBat)\b'
)
LIMB_ACTION = 'MaxPerfectCounterLimbBreak'
BAT_ACTION = 'MaxCounterReversalBat'


def build_cue_index(catalogue):
    index = {}
    for path, row in catalogue.items():
        if '/mmax/combat/' not in path:
            continue
        names = {s.strip() for s in row['authored_cue_names'].split('|')}
        points = _HIT.findall(row['authored_cue_times'])
        for action in (LIMB_ACTION, BAT_ACTION):
            if action not in names:
                continue
            times = {float(time) for time, tag in points if tag == action}
            index[path] = (action, min(times) if times else None)
    return index


def opposing_finish(age):
    """Two opposed contacts, then the 05e four-channel hit. LT/RT/LM/RM."""
    if age < .060:
        return 65, 0, 0, 100
    if age < .075:
        return 0, 0, 0, 0
    if age < .135:
        return 0, 65, 100, 0
    scale = max(0., 1. - max(0., age - .200) / .320) ** 1.15
    return tuple(round(v * scale) for v in (75, 75, 100, 100))


def execution_finish(age, decay):
    """The paired impulses and main decay are one motor command."""
    impulse = 30 if age < .040 else 10 if .070 <= age < .115 else 0
    main = round(100 * max(0., 1. - max(0., age - .085) / decay) ** 1.15)
    return impulse, impulse, main, main

