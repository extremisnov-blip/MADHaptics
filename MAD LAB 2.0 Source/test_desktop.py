import json, tempfile,time,unittest
from pathlib import Path
from timeline import load,frame,catalog,ZERO
from controller import Service,packet,project_output,XInput,Vibration
from controller_art import svg
import ctypes,xml.etree.ElementTree as ET
from sdl_route import probe
ROOT=Path(__file__).resolve().parent
class Fake:
    name='Mock';channels=4;connection='Mock'
    def __init__(self):self.writes=[];self.closed=False;self.fail=False
    def write(self,v):
        if self.fail:raise IOError('simulated failure')
        self.writes.append(tuple(v))
    def close(self):self.closed=True
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.fixture=Path(cls.tmp.name)/'synthetic.haptics.json'
        frames=[]
        for i in range(4837):
            v=[0,0,i%100,(i*3)%100];c=[i%40,0,30,10];h=[c[0],0,v[2],v[3]]
            frames.append([i*15,*[v,c,h,h],[None,None] if i%2 else [0,255],'synthetic',False,True])
        cls.fixture.write_text(json.dumps({'schema':'hfmdk.timeline.v1','motor_order':['lt','rt','left_body','right_body'],'duration_ms':4837*15,'video_start_ms':0,'frames':frames}),encoding='utf-8')
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_synthetic_capture(self):
        d=load(self.fixture);self.assertEqual(len(d['frames']),4837);self.assertTrue(any(f[3][0]>0 for f in d['frames']));self.assertIsNone(frame(d,-1));self.assertIsNone(frame(d,d['duration_ms']));self.assertTrue(any(f[5]==[None,None] for f in d['frames']))
    def test_pair(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);p=self.fixture;(root/'Clip.haptics.json').write_bytes(p.read_bytes());self.assertEqual(catalog(root)[0]['error'],'Missing video');(root/'clip.MP4').touch();self.assertIsNone(catalog(root)[0]['error']);(root/'clip.mkv').touch();self.assertEqual(catalog(root)[0]['error'],'Multiple matching videos')
    def test_hid_report(self):self.assertEqual(packet((60,0,50,10)),bytes([3,15,60,0,50,10,6,0,0]));self.assertEqual(packet(ZERO),bytes([3,15,0,0,0,0,0,0,0]))
    def test_expiry_and_qualification(self):
        s=Service(ROOT);b=Fake();s.backend=b
        try:
            s.submit((40,0,0,0));time.sleep(.04);self.assertTrue(all(x==ZERO for x in b.writes));s.qualified=s.enabled=True;s.submit((40,0,0,0));time.sleep(.045);self.assertIn((40,0,0,0),b.writes);time.sleep(.16);self.assertEqual(b.writes[-1],ZERO)
            s.pulse((0,50,0,0),.1);time.sleep(.045);self.assertEqual(b.writes[-1],(0,50,0,0));time.sleep(.15);self.assertEqual(b.writes[-1],ZERO)
            s.submit((20,20,20,20));time.sleep(.03);s.stop();self.assertEqual(b.writes[-1],ZERO)
        finally:s.close()
        self.assertTrue(b.closed);self.assertEqual(b.writes[-1],ZERO)
    def test_failure(self):
        s=Service(ROOT);b=Fake();s.backend=b;s.qualified=s.enabled=True;b.fail=True
        try:s.submit((10,0,0,0));time.sleep(.06);self.assertIsNone(s.backend);self.assertFalse(s.enabled);self.assertFalse(s.qualified);self.assertEqual(s.errors,1)
        finally:s.close()
    def test_body_only_projection(self):
        for mode in ((50,30,25,90),(0,0,12,1),(75,75,0,0)):
            self.assertEqual(project_output(mode,2),(0,0,mode[2],mode[3]));self.assertEqual(project_output(mode,4),mode)
        d=load(self.fixture)
        for index in (1,2,3):self.assertTrue(any(any(project_output(f[index],2)) for f in d['frames']))
    def test_xinput_channel_order(self):
        x=XInput.__new__(XInput);x.slot=0;seen=[]
        def set_state(slot,ptr):
            v=ctypes.cast(ptr,ctypes.POINTER(Vibration)).contents;seen.append((slot,v.left,v.right));return 0
        x.set=set_state;x.write((99,99,100,50));self.assertEqual(seen,[(0,65535,32768)])
    def test_long_pulse_expires(self):
        s=Service(ROOT);b=Fake();s.backend=b
        try:
            s.pulse((0,0,40,0),1.5);time.sleep(.85);self.assertEqual(b.writes[-1],(0,0,40,0));time.sleep(.75);self.assertEqual(b.writes[-1],ZERO)
        finally:s.close()
    def test_approved_vector(self):
        for v,p in [((0,0,0,0),(0,0)),((55,80,0,0),(255,125)),((0,0,80,65),(0,0))]:
            doc=ET.fromstring(svg(v,p,(.2,.4,.6,.8),.1));self.assertEqual(doc.attrib['viewBox'],'0 90 958 400')
            self.assertIn('M479 135H378',svg(v,p))
        self.assertIn('rotate(0.000 282 421) rotate(0.000 676 421)',svg((60,80,0,0),(255,0),t=.2))
    def test_sync_is_non_destructive(self):
        d=load(self.fixture);orig=d['frames'][100];t=orig[0];self.assertEqual(frame(d,t),orig);self.assertNotEqual(frame(d,t+120),orig);self.assertEqual(d['frames'][100],orig)
    def test_optional_sdl(self):
        with tempfile.TemporaryDirectory() as d:self.assertEqual(len(probe(Path(d)/'missing.dll')),3)
if __name__=='__main__':unittest.main()
