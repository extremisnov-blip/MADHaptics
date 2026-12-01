import unittest,sys
from pathlib import Path
from unittest.mock import patch
sys.path.append(str(Path(__file__).resolve().parent.parent/'Arbiter'))
from lab_playback import playback_levels,replay_available
from intensity_settings import DEFAULTS
from timeline import ZERO

SAMPLE=[0,(0,0,20,30),(5,15,0,30),(5,15,20,50),(5,15,20,50),(0,0),'custom',False,True]
class LabPatch(unittest.TestCase):
    def test_legacy_tracks_in_lab(self):
        data={'frames':[SAMPLE],'_times':[0]}
        self.assertFalse(replay_available(data))
        for mode,index in [('native',1),('custom',2),('hybrid',3)]:
            self.assertEqual(playback_levels(data,SAMPLE,0,mode,True,DEFAULTS),(SAMPLE[index],None))
    def test_off_and_missing_frame_always_silent(self):
        data={'replay_schema':3,'replay_frames':[{}],'_times':[0]}
        with patch('lab_playback.recompute') as r:
            self.assertEqual(playback_levels(data,SAMPLE,0,'off',True,DEFAULTS),(ZERO,None))
            self.assertEqual(playback_levels(data,None,0,'hybrid',True,DEFAULTS),(ZERO,None));r.assert_not_called()
    def test_complete_replay_uses_current_settings(self):
        data={'replay_schema':3,'replay_frames':[{'x':1}],'_times':[0]}
        settings={**DEFAULTS,'combat_intensity':'max'}
        with patch('lab_playback.recompute',return_value=(ZERO,ZERO,(30,20,50,80))) as r:
            self.assertEqual(playback_levels(data,SAMPLE,0,'hybrid',True,settings),((30,20,50,80),None));r.assert_called_once_with({'x':1},settings)
    def test_bad_replay_falls_back(self):
        data={'replay_schema':3,'replay_frames':[{}],'_times':[0]}
        with patch('lab_playback.recompute',side_effect=KeyError('bad')) as r:
            v,error=playback_levels(data,SAMPLE,0,'hybrid',True,DEFAULTS)
            self.assertEqual(v,SAMPLE[3]);self.assertIsNotNone(error)
            self.assertEqual(playback_levels(data,SAMPLE,0,'hybrid',True,DEFAULTS,True),(SAMPLE[3],None));r.assert_called_once()
    def test_recorded_silence_preserved(self):
        sample=list(SAMPLE);sample[3]=ZERO
        self.assertEqual(playback_levels({},sample,0,'hybrid',True,DEFAULTS),(ZERO,None))
    def test_showcase_unaffected(self):
        data={'replay_schema':3,'replay_frames':[{}],'_times':[0]}
        with patch('lab_playback.recompute') as r:
            self.assertEqual(playback_levels(data,SAMPLE,0,'native',False,DEFAULTS),(SAMPLE[1],None));r.assert_not_called()
if __name__=='__main__':unittest.main()
