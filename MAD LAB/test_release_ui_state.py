import unittest,tempfile
from pathlib import Path
from types import SimpleNamespace
from release_state import *
from controller import Service,project_output,ZERO
from test_desktop import Fake
import time
class ReleaseState(unittest.TestCase):
 def test_pts_parse(self):
  self.assertEqual(parse_pts('00:01:12.250'),72250);self.assertEqual(parse_pts('12.250'),12250);self.assertEqual(parse_pts('1:02'),62000)
  for value in ('-1','1:60','1.2345','NaN',''):
   with self.assertRaises(ValueError):parse_pts(value)
 def test_bounds(self):
  self.assertEqual(bounds(1000,10000,10000), (1000,10000));self.assertEqual(bounds(1000,10000,12000,{'schema':1,'start_ms':2000,'end_ms':8000}),(2000,8000));self.assertEqual(bounds(1000,10000,10000,{'schema':1,'start_ms':9000,'end_ms':11000}),(1000,10000));self.assertEqual(pts_path(Path('x.haptics.json')),Path('x.pts.json'))
 def test_reviews_connection_backend_and_firmware(self):
  rows=[dict(module='HID',vendor_id=1118,product_id=654,bus=1,release_number=1,product='Generic')];backend=SimpleNamespace(name='XInput',channels=2)
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'config.json';self.assertTrue(save_review(p,rows,backend,{'qualified':True}));self.assertTrue(lookup_review(p,rows,backend)['qualified']);self.assertIsNone(lookup_review(p,[dict(rows[0],bus=2)],backend));self.assertIsNone(lookup_review(p,[dict(rows[0],release_number=2)],backend));self.assertIsNone(lookup_review(p,rows,SimpleNamespace(name='WGI',channels=4)));self.assertFalse(save_review(p,[],backend,{}))
 def test_mixed(self):
  self.assertEqual(project_output((60,80,30,10),2,True),(0,0,72,82));self.assertEqual(project_output((60,80,30,10),4,True),(60,80,30,10));self.assertEqual(project_output(ZERO,2,True),ZERO);self.assertEqual(project_output((100,100,100,100),2,True),(0,0,100,100));self.assertEqual(project_output((100,50,0,0),2,True),(0,0,100,50))
 def test_qualification_not_gate(self):
  with tempfile.TemporaryDirectory() as t:
   s=Service(Path(t));b=Fake();s.backend=b;s.enabled=True;s.qualified=False
   try:s.submit((40,0,0,0));time.sleep(.04);self.assertIn((40,0,0,0),b.writes);time.sleep(.17);self.assertEqual(b.writes[-1],ZERO)
   finally:s.close()
if __name__=='__main__':unittest.main()
