import controller,sets,pathlib
def test_tracks():
 for c in sets.catalog(pathlib.Path('Captures')):
    print(c['title'],c['error'])
    d=c['data'];print(len(d['pads']))
    b=sets.replay(d,dict(sets.DEFAULT,movement_triggers='off',vehicle_triggers='off',combat_triggers='off'))
    changed=sum(x[4]!=y[4] for x,y in zip(d['frames'],b['frames']))
    print(changed)
    assert changed>0
if __name__=='__main__':test_tracks()
