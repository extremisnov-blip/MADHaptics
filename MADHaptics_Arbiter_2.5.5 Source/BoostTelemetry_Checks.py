import unittest
import settings_panel as prefs
from Integration_Checks import engine,play,D
from integration import BOOST
from new_driving import DriveTexture,BOOST_HOLD,BOOST_FADE

def driver(on=True,feel='intended2'):
    e=engine(**prefs.select(dict(prefs.BASE,boost_haptics=on),feel))
    play(e,D)
    e.position='driver';e.drive.driving=True;e.drive.mode(True);e.car_key='car-1'
    return e

def event(e,t,stamp=1000,caller='0x1234',thread=7):
    e.event({'type':'vehicle_telemetry','id':0,'eligible':True,'details':{'eligible':True,'vehicle_match':True,'vehicle':'car-1','caller_rva':caller,'thread_id':thread,'event_time_elapsed_ms':stamp}},t)

class BoostDetection(unittest.TestCase):
    def test_universal_detection_all_driving_feels(self):
        for feel in prefs.FEELS:
            e=driver(True,feel);event(e,1.0)
            self.assertIn('boost',e.drive.pulses)
            self.assertEqual(e.drive.pulses['boost'][0],1.0)
            self.assertEqual(e.drive.pulses['boost'][1][0][0],800)
            self.assertEqual(e.drive.pulses['boost'][1][-1][0],600)
            self.assertEqual(e.drive.drive_texture.boost_at,1.0)
    def test_duplicate_identity_and_genuine_retrigger(self):
        e=driver();event(e,1.0,1000);first=e.drive.pulses['boost']
        event(e,1.05,1000)
        self.assertIs(e.drive.pulses['boost'],first)
        event(e,1.30,1300)
        self.assertEqual(e.drive.pulses['boost'][0],1.30)
        self.assertEqual(e.drive.drive_texture.boost_at,1.30)
    def test_signature_duplicate_without_stamp(self):
        e=driver()
        for t in (1.0,1.05):
            e.event({'type':'vehicle_telemetry','id':0,'eligible':True,'details':{'eligible':True,'vehicle_match':True,'vehicle':'car-1','caller_rva':'0x1234','thread_id':7}},t)
        self.assertEqual(e.drive.pulses['boost'][0],1.0)
    def test_driver_only_and_vehicle_match(self):
        e=engine(**prefs.BASE);e.position='foot';e.drive.driving=False
        event(e,1.0);self.assertNotIn('boost',e.drive.pulses)
        e=driver();e.car_key='other';event(e,1.0);self.assertNotIn('boost',e.drive.pulses)
    def test_off_only_disables_custom_boost(self):
        e=driver(False);event(e,1.0)
        self.assertNotIn('boost',e.drive.pulses)
        self.assertTrue(e.native_enabled)
        self.assertFalse(e.drive.boost_haptics)
    def test_legacy_settings_migrate(self):
        old=prefs.public(prefs.BASE);old.pop('boost_haptics');old['enhanced_boost']=False;old['evade']='outside'
        migrated=prefs.read_profile(old)
        self.assertTrue(migrated['boost_haptics'])
        self.assertEqual(migrated['evade'],'on')
        self.assertNotIn('enhanced_boost',prefs.public(migrated))
    def test_airborne_boost_keeps_main_only_for_entire_episode(self):
        e=driver(True,'intended2')
        e.drive.airborne=True
        event(e,1.0)
        self.assertTrue(e.drive.drive_texture.boost_main_only)
        self.assertEqual(e.drive.drive_texture.boost_at,1.0)
        e.drive.airborne=False
        e.drive.motor(1.1)
        self.assertEqual(e.drive.drive_texture.boost_status,'airborne_main_only')

    def test_boost_output_is_shared_across_all_three_driving_feels(self):
        for feel in prefs.FEELS:
            e=driver(True,feel);event(e,1.0)
            out=e.mix(1.01,*e.sample(1.01))[0]
            self.assertGreater(out[0],0,feel)
            self.assertGreater(out[1],0,feel)
            self.assertGreater(out[2],0,feel)
            self.assertGreater(out[3],0,feel)

    def test_boost_ownership_releases_underlying_trigger_effect(self):
        e=driver(True,'intended2')
        e.effect(1.0,'Underlying trigger effect',2.0,lambda age:(70,80,0,0),50)
        event(e,1.0)
        self.assertNotEqual(e.mix(1.01,*e.sample(1.01))[0][:2],(70,80))
        out=e.mix(2.41,*e.sample(2.41))[0]
        self.assertEqual(out,(70,80,0,0))

    def test_airborne_boost_emits_main_only_and_preserves_other_trigger_effects(self):
        e=driver(True,'intended2')
        e.effect(1.0,'Underlying trigger effect',2.0,lambda age:(70,80,0,0),50)
        e.drive.airborne=True
        event(e,1.0)
        out=e.mix(1.01,*e.sample(1.01))[0]
        self.assertEqual(out[:2],(70,80))
        self.assertGreater(out[2],0);self.assertGreater(out[3],0)

    def test_confirmed_retrigger_restarts_intended_envelope(self):
        e=driver();event(e,1.0,1000);event(e,1.2,1200)
        self.assertEqual(e.drive.drive_texture.boost_at,1.2)
        self.assertAlmostEqual(BOOST_HOLD+BOOST_FADE,1.4)

if __name__=='__main__':unittest.main()
