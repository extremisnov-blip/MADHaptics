import unittest
from MadMax_HapticArbiter_Capture import HapticArbiter,capture_tracks,combat_origin_claim,GameplayMixer
Z=(0,0,0,0)
C=(100,100,0,0)
class OriginTests(unittest.TestCase):
    def setUp(self):self.a=HapticArbiter(origin_proxy=True);self.count=0
    def request(self,t,l,r=0,claim=False,driving=False,kind='native_request',age=0,count=None):
        if count is None:self.count+=1;count=self.count
        return self.a.update(dict(type=kind,left=l,right=r,count=count,live=True,fault=None,age_ms=age),t,claim,driving)
    def test_suppressed_tail(self):
        self.request(1,40000,claim=True);self.assertEqual(self.a.decide(1,C,True),C)
        self.request(1.2,10000,claim=False);self.assertEqual(self.a.decide(1.21,Z,False),Z)
        self.assertEqual(self.a.origin.state,'suppressed')
    def test_admitted_overlay(self):
        self.request(1,32768,16384);self.assertEqual(self.a.decide(1,C,True),(100,100,50,25))
        self.assertEqual(self.a.decide(1,(20,30,10,0),True),(20,30,10,25))
        self.assertEqual(self.a.decide(1.1,Z,False),(0,0,50,25))
    def test_protected_silence(self):
        self.request(1,40000);self.assertEqual(self.a.decide(1.1,Z,True),Z)
        self.assertEqual(self.a.origin.state,'admitted')
    def test_new_origin_after_zero(self):
        self.request(1,10000,claim=True);self.request(1.1,0);self.request(1.11,65535)
        self.assertEqual(self.a.decide(1.11,Z,False),(0,0,100,0));self.assertEqual(self.a.origin.episode,2)
    def test_ambiguous_rise(self):
        self.request(1,10000,claim=True);events=self.request(1.2,50000)
        self.assertEqual(events[0]['type'],'native_possible_retrigger');self.assertEqual(self.a.decide(1.2,Z,False),Z)
    def test_raw_nonzero_even_when_rounded_zero(self):
        self.request(1,1,claim=True);self.request(1.2,50000)
        self.assertEqual(self.a.origin.episode,1);self.assertEqual(self.a.decide(1.2,Z,False),Z)
    def test_repeated_status_no_new_origin(self):
        self.request(1,40000,claim=True);self.request(1.1,40000,kind='arbiter_status')
        self.assertEqual(self.a.origin.episode,1);self.assertEqual(self.a.decide(1.1,Z,False),Z)
    def test_stale_does_not_reset(self):
        self.request(1,40000,claim=True);self.request(1.6,40000,kind='arbiter_status',age=600,count=1)
        self.assertEqual(self.a.decide(1.6,Z,False),Z);self.request(1.7,40000)
        self.assertEqual(self.a.decide(1.7,Z,False),Z)
    def test_capture_raw_and_hybrid(self):
        self.request(1,65535,claim=True)
        self.assertEqual(capture_tracks(self.a,1.1,Z,False),(True,(0,0,100,0),Z,Z))
        self.a.native_only=True;self.assertEqual(self.a.decide(1.1,Z,False),(0,0,100,0))
        self.assertEqual(capture_tracks(self.a,1.1,Z,False)[3],Z)
    def test_vehicle_mixing(self):
        self.request(1,65535,claim=True,driving=True);self.a.proxy_scope=False;self.a.driving=True
        self.assertEqual(self.a.decide(1,C,True),(100,100,100,0));self.assertEqual(self.a.decide(1.1,Z,False),(0,0,100,0))
    def test_status_expiry(self):
        self.request(1,65535);self.assertEqual(self.a.decide(1.46,C,True),Z)
    def test_claim_without_motor_sample(self):
        g=GameplayMixer();g.pulse.offer('ply.counter.executed',1,1)
        self.assertTrue(combat_origin_claim(1.07,g));self.assertFalse(combat_origin_claim(2,g))
        g.telegraph.update(1,2,2);self.assertFalse(combat_origin_claim(2.01,g))
if __name__=='__main__':unittest.main()
