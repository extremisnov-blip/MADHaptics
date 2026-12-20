import unittest,tempfile,queue,io,gzip,json
from pathlib import Path
from unittest.mock import patch
from Replay import check,simulation,ORDER,SCHEMA
from capture_stream import Recorder
import settings_panel as prefs
from food25 import CLIPS

def session(folder,n=240):
    d=prefs.BASE.copy()
    r=simulation(dict(settings=d,start=99.,channels=4,mode='normal',drink='dpad_up'))
    rec=r.capture=Recorder(folder,d,4,'normal',99.,print)
    last=0.
    for i in range(n):
        t=100+i*.008
        wall=1700000000000+i*8
        if i%12==0:r.events.put((t,dict(type='animation_playback',clip_paths=['animations/characters/mmax/world_interaction/'+next(iter(CLIPS))+'.ban'],clock_s=3.4+i*.008)))
        if i%10==0:r.events.put((t,dict(type='native_request',left=23456,right=12000,ms=wall-12)))
        if i%50==0:r.events.put((t,dict(type='audio_playback',name='eng_start',result=0,call_utc_ms=wall)))
        if i==30:r.test_labels.put('F8 marker')
        with patch('FinalTest.time.monotonic',return_value=t),patch('FinalTest.time.time',return_value=wall/1000):r.drain()
        rec.send('tick',t=t)
        r.engine.tick(t)
        if i%4==0:r.accept_pad(dict(lt=0,rt=80,buttons={'a':False},lx=0,ly=0),t)
        last=r.capture_frame(t,last)
    return rec.close()

class CaptureTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=session(folder.name)
    def test_roundtrip(self):
        output=io.StringIO()
        result=check(self.path,output)
        self.assertEqual(result['result'],'PASS',result)
        self.assertEqual(result['counts']['frame'],240)
        self.assertGreater(result['counts']['active'],0)
        self.assertEqual(result['markers_ms'],[1240])
        self.assertEqual(check(self.path,candidate=io.StringIO(output.getvalue()))['result'],'PASS')
        lines=output.getvalue().splitlines()
        row=lines[1].split(',')
        row[6]='101'
        lines[1]=','.join(row)
        self.assertEqual(check(self.path,candidate=io.StringIO('\n'.join(lines)))['differences']['candidate'],1)
    def test_mismatch(self):
        with gzip.open(self.path,'rt') as f:data=list(map(json.loads,f))
        next(x for x in data if x['kind']=='frame')['requested'][1]=101
        with gzip.open(self.path,'wt') as f:
            for x in data:f.write(json.dumps(x)+'\n')
        self.assertEqual(check(self.path)['result'],'MISMATCH')
    def test_gap(self):
        with gzip.open(self.path,'rt') as f:lines=f.readlines()
        with gzip.open(self.path,'wt') as f:f.writelines(lines[:5]+lines[6:])
        with self.assertRaises(ValueError):check(self.path)
    def test_truncated(self):
        self.path.write_bytes(self.path.read_bytes()[:-15])
        with self.assertRaises((EOFError,ValueError,OSError)):check(self.path)
