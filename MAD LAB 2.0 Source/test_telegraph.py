"""Replay the Combat set with authored and accessibility feedback."""
from pathlib import Path
from sets import DEFAULT,unpack,replay
def test_combat():
    p=next(Path('Captures').glob('*01-30-01.madlab'))
    d=unpack(p,p.stat().st_mtime_ns,p.stat().st_size)
    assert DEFAULT['telegraph_intensity']=='off'
    for adapt in (False,True):
        off=replay(d,DEFAULT,adapt)
        high=replay(d,dict(DEFAULT,telegraph_intensity='high'),adapt)
        changed=[(a,b) for a,b in zip(off['frames'],high['frames']) if a[4]!=b[4]]
        print('adapt',adapt,'changed',len(changed),'warnings',sum(f[6]=='counter telegraph' for f in high['frames']),flush=True)
        assert changed
        assert not any(f[6]=='counter telegraph' for f in off['frames'])
        assert all(a[4][2:]==b[4][2:] for a,b in changed) if not adapt else all(not any(b[4][:2]) for a,b in changed)
if __name__=='__main__':test_combat()
