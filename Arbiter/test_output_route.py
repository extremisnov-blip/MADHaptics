import sys,unittest
from pathlib import Path

from x1nput_route import candidates,packet,HotRoute,ZERO,open_selected
from output_route import GuardedOutput,choose

def device(bus,pid,path):return dict(vendor_id=0x045e,product_id=pid,bus_type=bus,usage_page=1,usage=5,path=path)
USB=device(1,0x02ff,b'usb');BT=device(2,0x0b13,b'bt')
class Fake:
    def __init__(self,d,history):self.path=d['path'];self.name=self.path.decode();self.details={'bus':d['bus_type']};self.history=history;self.closed=False;self.fail=False
    def write(self,v):
        assert not self.closed
        if self.fail:raise IOError('unplugged')
        self.history.append((self.path,tuple(v)))
    def close(self):
        try:self.write(ZERO)
        finally:self.closed=True;self.history.append((self.path,'closed'))
class Tests(unittest.TestCase):
    def setUp(self):self.pads=[USB];self.history=[];self.routes=[]
    def make(self,d):
        assert all(r.closed for r in self.routes), 'two writers open'
        r=Fake(d,self.history);self.routes.append(r);return r
    def route(self):return HotRoute(lambda:self.pads,self.make)
    def test_usb_identical(self):self.assertEqual(packet((10,25,50,100)),bytes([3,15,26,64,128,255,6,0,0]))
    def test_bt_proven(self):self.assertEqual(packet((10,25,50,100),2),bytes([3,15,10,25,50,100,6,0,0]))
    def test_zero_and_clamp(self):
        for b in (1,2):self.assertEqual(packet(ZERO,b),bytes([3,15,0,0,0,0,0,0,0]))
        self.assertEqual(packet((-20,120,0,0),2)[2:6],bytes([0,100,0,0]))
    def test_filters(self):
        self.assertEqual(candidates([USB,BT,USB,device(2,0x9999,b'unknown')]),[USB,BT]);self.assertEqual(candidates([USB,BT],'bluetooth'),[BT]);self.assertEqual(candidates([USB,BT],'usb'),[USB])
    def test_switch_both_ways(self):
        r=self.route();r.write((10,20,30,40));self.pads=[BT];r.maintain()
        self.assertEqual(self.history[-3:],[(b'usb',ZERO),(b'usb','closed'),(b'bt',ZERO)]);self.assertEqual(r.last,ZERO)
        r.write((40,30,20,10));self.pads=[USB];r.maintain();self.assertEqual(self.history[-3:],[(b'bt',ZERO),(b'bt','closed'),(b'usb',ZERO)]);r.close()
    def test_gap_no_replay(self):
        r=self.route();self.pads=[];r.maintain();self.assertEqual(r.write((100,0,0,0)),ZERO)
        self.pads=[BT];r.maintain();self.assertEqual(self.history[-1],(b'bt',ZERO));r.close()
    def test_ambiguous(self):
        r=self.route();self.pads=[USB,BT];r.maintain();self.assertIsNone(r.active);self.assertEqual(r.write((5,0,0,0)),ZERO);self.pads=[BT];r.maintain();self.assertEqual(r.name,'bt');r.close()
    def test_disconnect_during_write(self):
        r=self.route();r.active.fail=True;self.pads=[];self.assertEqual(r.write((10,10,0,0)),ZERO);self.assertIsNone(r.active)
    def test_fault_still_present(self):
        r=self.route();r.active.fail=True
        with self.assertRaises(IOError):r.write((10,10,0,0))
    def test_watchdog(self):
        now=[1.];r=self.route();g=GuardedOutput(r,lambda:now[0],False);g.write((10,20,30,40));now[0]+=.2;g.check_deadline();self.assertTrue(g.fault);self.assertEqual(r.last,ZERO);g.close()
    def test_bt_fallback_only(self):
        attempts=[]
        def factory(info,legacy=False):
            attempts.append(legacy)
            if not legacy:raise OSError('direct failed')
            return self.make(info)
        route=open_selected(info=BT,factory=factory)
        self.assertEqual(attempts,[False,True]);self.assertIn('direct failed',route.details['fallback_reason']);route.close()
    def test_usb_no_fallback(self):
        attempts=[]
        def factory(info,legacy=False):attempts.append(legacy);raise OSError('USB failed')
        with self.assertRaises(OSError):open_selected(info=USB,factory=factory)
        self.assertEqual(attempts,[False])
    def test_default_and_no_wgi(self):
        route,errors=choose(hot_factory=self.route)
        self.assertEqual(route.name,'usb');self.assertEqual(errors,[]);route.close()
        with self.assertRaises(ValueError):choose('wgi')
    def test_startup_ambiguous(self):
        self.pads=[USB,BT]
        with self.assertRaises(RuntimeError):choose(hot_factory=self.route)
        self.assertEqual(self.routes,[])
if __name__=='__main__':unittest.main(verbosity=2)
