"""Only UI state belongs here. A disabled control retains its value."""
def blocked(modern,vehicle,basic,food,experimental,diagnostics):
    reasons={}
    if modern:
        for k in ('pressure','fifth_gear_intensity'):reasons[k]='Legacy'
    else:
        for k in ('trigger_strength','drive_cruise','drive_turbulence'):reasons[k]='Intended 0.5 / Intended'
    if not vehicle:
        for k in ('pressure','trigger_strength','adaptive','shifts'):reasons[k]='Vehicle'
    if not basic:reasons['combat_intensity']='Basic hits and weapon fallback'
    if not food:reasons['timing']='Eating food'
    if experimental:
        for k in ('backend','adapt'):reasons[k]='Experimental Hardware'
    if not diagnostics:reasons['verbose']='Detailed diagnostics (keep sessions)'
    return reasons
