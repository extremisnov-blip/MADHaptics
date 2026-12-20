"""Offline 08 checks. No game or physical output."""
import io, json, queue, unittest
import FinalTest as app
from Combat_Checks import pick, play, move, frame, game, ZERO
from field08 import Engine

def fresh():
    return Engine(lambda *a,**kw:None)

class Checks(unittest.TestCase):
    def test_hits(self):
        for i in (0,1,4,5,6,7,8):
            e=fresh()
            move(e,i,1)
            game(e,'ply.camera.shake.light',1.004)
            self.assertEqual(frame(e,1.024),(0,0,18,80) if i==1 else (0,0,12,68))
            self.assertEqual(len([a for a in e.effects if a[4].startswith('08 basic')]),1)
            e.set_basic(False)
            self.assertEqual(frame(e,1.04),ZERO)
            move(e,i,2)
            self.assertEqual(frame(e,2.03),ZERO)

    def test_no_whiff(self):
        e=fresh()
        game(e,'ply.camera.shake.light',1)
        self.assertEqual(frame(e,1.08),ZERO)
        play(e,pick('attack_starter_light_near_cross_lf_rh'),2,.22)
        self.assertEqual(frame(e,2.03),ZERO)
        game(e,'ply.camera.shake.light',2.04)
        self.assertEqual(frame(e,2.11),(0,0,12,68))

    def test_weapon(self):
        for dedicated in (False,True):
            e=fresh()
            play(e,pick('2h_attack_sweep_light_lf'),1,.24)
            game(e,'ply.camera.shake.critical',1.01)
            if dedicated:move(e,17,1.065)
            v=frame(e,1.10)
            self.assertEqual(v,(0,0,12,68) if not dedicated else (0,0,43,55))

    def test_transition(self):
        for clip in ('parry_disarm_bat_r','parry_perfect_flying_armbar','fury_piledriver','brutality_critical_necksnap_front_start'):
            e=fresh()
            move(e,0,1)
            play(e,pick(clip),1.01)
            move(e,1,1.02)
            frame(e,1.05)
            self.assertIsNone(e.pending_hit)
            self.assertFalse(any(x[4].startswith('08 basic') for x in e.effects))

    def test_record(self):
        r=app.Runtime(queue.Queue())
        r.file=io.StringIO()
        r.armed_at=0
        r.put(dict(type='basic_setting',enabled=False))
        r.feed(dict(type='field_audio',name='explosion',result=0))
        r.feed(dict(type='animation_playback',clip_paths=['/scav/wallcombo.ban'],clock_s=.1,weight=1))
        for n in (0,123,400,0):r.put(dict(type='native_request',left=n,right=n))
        r.drain()
        events=[json.loads(l) for l in r.file.getvalue().splitlines()]
        self.assertEqual(sum(e['type']=='field_observation' for e in events),2)
        self.assertEqual(next(e['peak'] for e in events if e['type']=='native_end'),[400,400])
        self.assertFalse(r.engine.basic_enabled)
        self.assertFalse(r.engine.effects)
if __name__=='__main__':unittest.main()
