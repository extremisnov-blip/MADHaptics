"""Shared door and smash feedback. Each interaction owns its own count."""
def strike(count,elapsed):
    if elapsed<.12:return None
    return min(3,count+1) if elapsed<1.25 else 1

def strength(count):return (70,85,100)[count-1]

def shape(count,age):
    gain=max(0,1-max(0,age-.07)/.50)**1.15
    return (round(strength(count)*gain),)*4
