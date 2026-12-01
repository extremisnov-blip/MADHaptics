import unittest, ctypes as C
from types import SimpleNamespace
from unittest.mock import Mock, patch
from minput import DB, ROWS, identify, label, identities, open_arbiter, open_lab, project, XInputRoute, _Vibration, ZERO
from x1nput_route import candidates, packet


def device(v,p,bus=1,path=b'one'):
    return dict(vendor_id=v,product_id=p,bus_type=bus,usage_page=1,usage=5,path=path)
USB=device(0x045e,0x0b12);BT=device(0x045e,0x0b13,2,b'bt');RED=device(0x045e,0x028e);AOL=device(0x413d,0x2131);UNKNOWN=device(0x1111,0x2222)
class Xi:
    def __init__(self,slots):self._slots=slots;self.slot=None
    def slots(self):return self._slots
class Tests(unittest.TestCase):
    def test_shared_id(self):
        d=identify(RED);self.assertTrue(d['recognized']);self.assertIn('may be Redgear',d['model']);self.assertFalse(candidates([RED]))
    def test_redgear_and_cosmic_byte(self):
        for p,n in [(0x0580,'Redgear'),(0x057a,'Cosmic Byte')]:
            d=device(0x2563,p);self.assertIn(n,identify(d)['model']);self.assertFalse(candidates([d]))
    def test_aolion(self):self.assertIn('AOLION',label([AOL]));self.assertFalse(candidates([AOL]))
    def test_unknown(self):self.assertFalse(identify(UNKNOWN)['recognized']);self.assertIn('uncatalogued',label([UNKNOWN]))
    def test_ignore_non_controller(self):self.assertEqual(identities([dict(USB,usage=2)]),[])
    def test_labels_and_dedup(self):self.assertEqual(len(identities([USB,USB])),1);self.assertIn('Multiple',label([USB,RED]))
    def test_catalog_unique(self):self.assertEqual(len(DB),len(ROWS));self.assertGreaterEqual(len(DB),50)
    def test_direct_unchanged(self):
        route=SimpleNamespace(active=True);hot=Mock(return_value=route);xi=Mock();self.assertIs(open_arbiter(enumerator=lambda:[USB],hot_factory=hot,xi_factory=xi)[0],route);hot.assert_called_once_with();xi.assert_not_called()
        self.assertEqual(packet((10,25,50,100)),bytes([3,15,26,64,128,255,6,0,0]));self.assertEqual(packet((10,25,50,100),2),bytes([3,15,10,25,50,100,6,0,0]))
    def test_xinput_fallback(self):
        hot=Mock();xi=Mock();route,_,name,_=open_arbiter(enumerator=lambda:[RED],hot_factory=hot,xi_factory=xi);self.assertIs(route,xi.return_value);xi.assert_called_once_with(required_slot=0);hot.assert_not_called();self.assertIn('028E',name)
    def test_unknown_only_standard_api(self):
        hot=Mock();xi=Mock();open_arbiter(enumerator=lambda:[UNKNOWN],hot_factory=hot,xi_factory=xi);hot.assert_not_called();xi.assert_called_once_with(required_slot=0)
    def test_direct_failure_no_unsafe_fallback(self):
        xi=Mock()
        with self.assertRaises(RuntimeError):open_arbiter(enumerator=lambda:[USB],hot_factory=lambda:SimpleNamespace(active=None,reason='failed'),xi_factory=xi)
        xi.assert_not_called()
    def test_multiple_direct_fail(self):
        hot=Mock();xi=Mock()
        with self.assertRaises(RuntimeError):open_arbiter(enumerator=lambda:[USB,BT],hot_factory=hot,xi_factory=xi)
        hot.assert_not_called();xi.assert_not_called()
    def test_sdl_explicit_only(self):
        xi=Mock();sdl=Mock();route,*_=open_arbiter('minput-sdl',enumerator=lambda:[RED],xi_factory=xi,sdl_factory=sdl);xi.assert_called_once_with(required_slot=0,probe_only=True);route.write.assert_called_once_with(ZERO);self.assertIs(route,sdl.return_value)
    def test_sdl_failed_neutral(self):
        sdl=Mock();sdl.return_value.write.side_effect=IOError('failed')
        with self.assertRaises(IOError):open_arbiter('minput-sdl',enumerator=lambda:[RED],xi_factory=Mock(),sdl_factory=sdl)
        sdl.return_value.close.assert_called_once()
    def test_lab_360(self):
        xi=Xi([1]);wgi=Mock();sdl=Mock();direct=Mock();self.assertIs(open_lab([RED],xi,wgi,direct,sdl),xi);self.assertEqual(xi.slot,1);wgi.assert_not_called();sdl.assert_not_called();direct.assert_not_called()
    def test_lab_direct(self):
        wgi=Mock();sdl=Mock();direct=Mock();self.assertIs(open_lab([USB],Xi([0]),wgi,direct,sdl),direct.return_value);direct.assert_called_once_with('auto');wgi.assert_not_called();sdl.assert_not_called()
    def test_lab_other_sdl_wgi_xinput(self):
        xi=Xi([0]);wgi=Mock();sdl=Mock();self.assertIs(open_lab([AOL],xi,wgi,sdl_factory=sdl),sdl.return_value);wgi.assert_not_called();sdl.side_effect=RuntimeError('unavailable');self.assertIs(open_lab([AOL],xi,wgi,sdl_factory=sdl),wgi.return_value);wgi.side_effect=RuntimeError('unavailable');self.assertIs(open_lab([AOL],xi,wgi,sdl_factory=sdl),xi)
    def test_lab_multi_slots(self):
        wgi=Mock();direct=Mock()
        with self.assertRaises(RuntimeError):open_lab([USB],Xi([0,1]),wgi,direct)
        wgi.assert_not_called();direct.assert_not_called()
    def test_project_no_remap(self):self.assertEqual(project((100,40,10,30),2),(0,0,10,30));self.assertEqual(project((100,40,10,30),4),(100,40,10,30));self.assertEqual(project((100,100,0,0),2),ZERO)
    def test_xinput_actual_and_close(self):
        xi=XInputRoute.__new__(XInputRoute);xi.closed=False;xi.slot=0;writes=[]
        def setter(i,ptr):
            p=C.cast(ptr,C.POINTER(_Vibration)).contents;writes.append((i,p.left,p.right));return 0
        xi.set=setter;self.assertEqual(xi.write((100,100,50,100)),(0,0,50,100));self.assertEqual(writes[-1],(0,32768,65535));xi.close();self.assertEqual(writes[-1],(0,0,0));self.assertTrue(xi.closed)
    def test_xinput_health_changes(self):
        xi=XInputRoute.__new__(XInputRoute);xi.closed=False;xi.slot=0;xi.paths=frozenset([b'a']);xi.slots=lambda:[0]
        with patch.object(xi,'_paths',return_value=frozenset([b'a'])):self.assertTrue(xi.connected())
        with patch.object(xi,'_paths',return_value=frozenset([b'b'])):self.assertFalse(xi.connected())
        xi.slots=lambda:[0,1];self.assertFalse(xi.connected())
if __name__=='__main__':unittest.main()
