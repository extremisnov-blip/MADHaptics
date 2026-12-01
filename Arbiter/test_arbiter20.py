import unittest
from MadMax_HapticArbiter_Capture import Telegraph,GameplayMixer,HapticArbiter,Vehicle,combat_origin_claim,ENTRY_ROAR_FALLBACK
Z=(0,0,0,0)
class TuningTests(unittest.TestCase):
    def test_refresh_does_not_restart(self):
        t=Telegraph();t.update(.98,1,1);t.update(.95,1.025,1.025);self.assertEqual(t.changed,1)
        self.assertEqual(t.value(1.06),40);t.update(.29,1.08,1.08);t.update(.23,1.11,1.11)
        self.assertEqual(t.changed,1.08);self.assertEqual(t.value(1.15),80)
        t.update(.33,1.16,1.16);self.assertEqual(t.value(1.17),80)
        t.update(0,1.18,1.18);self.assertEqual(t.value(1.18),0)
        t.update(0,1.205,1.205);self.assertEqual(t.value(1.21),0)
    def test_timeout_and_new_origin(self):
        t=Telegraph();t.update(1,1,1);self.assertTrue(t.expire(1.101));self.assertEqual(t.value(1.101),0)
        t.update(.98,1.2,1.2);self.assertEqual(t.value(1.2),0);self.assertEqual(t.decision,'parry_start')
    def test_ready_priority_native_body_and_expiry(self):
        g=GameplayMixer();a=HapticArbiter(origin_proxy=True)
        g.update({'type':'combat_event','name':'ply.counter.ready'},1,1)
        self.assertEqual(g.motor(1,Z),(100,100,0,0));self.assertFalse(combat_origin_claim(1,g))
        self.assertEqual(g.update({'type':'combat_event','name':'ply.counter.ready'},1.02,1.02),'duplicate_cue')
        self.assertEqual(g.update({'type':'combat_move','move_id':1},1.05,1.05),'lower_priority')
        a.ready_body_passthrough=True
        a.update(dict(type='native_request',left=32768,right=65535,count=1,live=True,fault=None,age_ms=0),1.1,False)
        self.assertEqual(a.decide(1.1,g.motor(1.1,Z),True),(100,100,50,100))
        self.assertEqual(g.motor(1.299,Z),(100,100,0,0));self.assertEqual(g.motor(1.301,Z),Z)
        a.ready_body_passthrough=False;self.assertEqual(a.decide(1.301,Z,False),(0,0,50,100))
        self.assertEqual(g.update({'type':'combat_event','name':'ply.counter.executed'},1.6,1.6),'start')
        self.assertEqual(g.motor(1.6,Z),(0,0,20,90))
    def test_ready_exception_does_not_readmit_old_suppressed_episode(self):
        a=HapticArbiter(origin_proxy=True);a.update(dict(type='native_request',left=65535,right=0,count=1,live=True,fault=None,age_ms=0),1,True)
        a.ready_body_passthrough=True;self.assertEqual(a.decide(1.1,(100,100,0,0),True),(100,100,100,0))
        a.ready_body_passthrough=False;self.assertEqual(a.decide(1.31,Z,False),Z)
    def test_icon_native_and_custom_overlap(self):
        g=GameplayMixer();a=HapticArbiter(origin_proxy=True)
        g.update({'type':'parry_progress','remaining':1},1,1)
        g.update({'type':'parry_progress','remaining':.9},1.06,1.06)
        def mix(t):
            a.icon_body_claim=combat_origin_claim(t,g) if g.normal_icon_overlay(t) else None
            return a.decide(t,g.motor(t,Z),True)
        self.assertFalse(combat_origin_claim(1.06,g))
        a.update(dict(type='native_request',left=32768,right=65535,count=1,live=True,fault=None,age_ms=0),1.06,combat_origin_claim(1.06,g))
        self.assertEqual(mix(1.06),(40,40,50,100))
        self.assertEqual(a.origin.state,'admitted')
        g.update({'type':'combat_move','move_id':0},1.07,1.07)
        self.assertEqual(mix(1.07),(40,40,12,68))
        g.update({'type':'parry_progress','remaining':.8},1.1,1.1)
        self.assertTrue(combat_origin_claim(1.1,g))
        a.update(dict(type='native_request',left=0,right=0,count=2,live=True,fault=None,age_ms=0),1.1,True)
        a.update(dict(type='native_request',left=65535,right=0,count=3,live=True,fault=None,age_ms=0),1.11,True)
        self.assertEqual(a.origin.state,'suppressed')
        g.update({'type':'parry_progress','remaining':.2},1.19,1.19)
        g.update({'type':'parry_progress','remaining':.15},1.26,1.26)
        self.assertEqual(mix(1.26),(80,80,0,0))
        self.assertEqual(a.origin.state,'suppressed')
    def test_icon_protected_silence_and_legacy(self):
        for proxy in (True,False):
            a=HapticArbiter(origin_proxy=proxy)
            a.update(dict(type='native_request',left=65535,right=65535,count=1,live=True,fault=None,age_ms=0),1,False)
            a.icon_body_claim=True
            self.assertEqual(a.decide(1.01,(40,40,0,0),True),(40,40,0,0))
            a.icon_body_claim=False
            self.assertEqual(a.decide(1.02,(40,40,0,0),True),(40,40,100,100))
            a.icon_body_claim=None
            self.assertEqual(a.decide(1.03,Z,False),(0,0,100,100))
    def test_icon_exclusions(self):
        g=GameplayMixer();g.update({'type':'parry_progress','remaining':1},1,1)
        self.assertTrue(g.normal_icon_overlay(1.01))
        g.update({'type':'unblockable_icon'},1.02,1.02)
        self.assertFalse(g.normal_icon_overlay(1.03));self.assertTrue(combat_origin_claim(1.03,g))
        g.update({'type':'combat_event','name':'ply.counter.ready'},1.04,1.04)
        self.assertFalse(g.normal_icon_overlay(1.05));self.assertFalse(combat_origin_claim(1.05,g))
    def test_rpm_bands(self):
        for gear,lo,hi in [(1,30,40),(4,35,45),(5,40,80)]:
            v=Vehicle();v.mode(True);v.wake_pending=False
            def drive(t,rpm):
                for i in range(100):
                    now=t+i*.04
                    for name,val in [('rpm',rpm),('gear',gear),('contact_candidate',1)]:v.update(dict(type='state',name=name,value=val,context='car'),now)
                    v.update(dict(type='input',lt=0,rt=180),now);out=v.motor(now)
                return out[1]
            low=drive(1,.1);high=drive(5,1.0)
            self.assertTrue((30 if gear==5 else lo)<=low<=hi,(gear,low))
            if gear==1:self.assertEqual(high,hi)
            elif gear==4:self.assertTrue(4<=high<low);self.assertEqual(round(v.rpm_level),hi)
            else:self.assertTrue(v.fifth_texture.active);self.assertEqual(round(v.rpm_level),hi);self.assertTrue(10<=high<low)
    def test_timer(self):self.assertEqual(ENTRY_ROAR_FALLBACK,2.85)
if __name__=='__main__':unittest.main()
