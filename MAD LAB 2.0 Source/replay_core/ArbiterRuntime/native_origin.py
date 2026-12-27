"""Conservative episode proxy for the *mixed* native XInput stream.
No lookahead, delays, or inferred effect IDs. Explicit raw zero separates episodes.
"""
ZERO=(0,0,0,0)

class NativeOrigin:
    def __init__(self):
        self.raw=(0,0);self.episode=0;self.state='idle';self.origin=None
        self.origin_claim=None;self.last_count=0;self.last_rise=-float('inf')

    def observe(self,left,right,count,at,claim,driving=False,kind='native_request'):
        if count<=self.last_count:return []
        self.last_count=count
        raw=(left,right);old=self.raw;self.raw=raw;events=[]
        if not any(raw):
            if any(old):
                events.append(dict(type='native_episode_end',episode=self.episode,state=self.state,duration_ms=round(max(0,at-self.origin)*1000,2)))
            self.state='idle';self.origin=None;self.origin_claim=None
        elif not any(old):
            self.episode+=1;self.origin=at;self.origin_claim=bool(claim);self.last_rise=-float('inf')
            self.state='outside_scope' if driving else ('suppressed' if claim else 'admitted')
            events.append(dict(type='native_episode_origin',episode=self.episode,state=self.state,claim=bool(claim),driving=bool(driving),raw=list(raw),observation=kind))
        elif raw!=old and max(n-o for n,o in zip(raw,old))>=7864 and at-self.last_rise>=.10:
            # An abrupt rise can be a new mixed effect or a stage of the old one.
            # Never automatically readmit residue based on this ambiguous evidence.
            self.last_rise=at
            events.append(dict(type='native_possible_retrigger',episode=self.episode,state=self.state,previous=list(old),raw=list(raw),claim=bool(claim),driving=bool(driving)))
        return events

    def mix(self,native,custom,claim):
        native=tuple(native);custom=tuple(custom)
        admitted=self.state=='admitted'
        if not claim:return (native if admitted else ZERO),'native' if admitted or not any(native) else 'native_suppressed'
        # A whole silent custom segment is intentionally protected. Otherwise
        # custom owns active channels; only its unused channels accept admitted native.
        if not any(custom) or not admitted:return custom,'custom'
        out=tuple(c if c else n for c,n in zip(custom,native))
        return out,'overlay' if out!=custom else 'custom'
