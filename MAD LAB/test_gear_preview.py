import unittest
from gear_preview import build_preview,preview_at,phase_at,legacy_vehicle_tracks,ZERO,DURATION
from fifth_gear import FifthGearTexture,FIFTH_GEAR_REVISION

class GearPreviewTests(unittest.TestCase):
    def test_conservative_full_repeat_reset(self):
        rows=build_preview('conservative');rt=lambda t:preview_at(rows,t,'default')[1]
        self.assertGreater(max(rt(i/100) for i in range(800)),20)
        self.assertEqual(max(rt(i/100) for i in range(900,2600)),20)
        for t,expected in [(10.1,10),(13.9,10),(15,8),(16,6),(17,5),(25,5)]:self.assertEqual(rt(t),expected)
        self.assertGreater(max(rt(i/100) for i in range(2750,3200)),20)
        self.assertEqual(preview_at(rows,DURATION,'default'),ZERO)
    def test_tail_shared_with_arbiter(self):
        rows=build_preview('conservative','burnout');self.assertGreater(min(preview_at(rows,3.1,'default')),0)
        self.assertEqual(preview_at(rows,6.7,'default'),ZERO)
        self.assertGreater(min(preview_at(rows,7.1,'default')),49)
    def test_all_presets_and_scaling(self):
        for preset,expected in [('default',20),('intense',35),('conservative',10)]:
            rows=build_preview(preset);self.assertEqual(preview_at(rows,11,'default'),(0,expected,0,0))
            self.assertEqual(preview_at(rows,11,'default','off'),ZERO)
            self.assertEqual(preview_at(rows,11,'default','low')[1],round(expected*.75))
            self.assertEqual(preview_at(rows,11,'default','high')[1],round(expected*1.25))
        rows=build_preview('default','fourth');self.assertEqual(preview_at(rows,11,'default'),(0,8,0,0));self.assertEqual(preview_at(rows,25,'default'),(0,4,0,0))
    def test_capture_version_metadata(self):
        old={'driving':True,'replay':{}}
        new={'driving':True,'replay':{'fifth_gear_revision':FIFTH_GEAR_REVISION}}
        for records,expected in [([old],True),([new],False),([new,old],True),([{'driving':False,'replay':{}}],False),([],False)]:
            self.assertEqual(legacy_vehicle_tracks({'replay_frames':records}),expected)
    def test_preview_deterministic(self):
        self.assertEqual(build_preview('conservative'),build_preview('conservative'))

if __name__=='__main__':unittest.main()
