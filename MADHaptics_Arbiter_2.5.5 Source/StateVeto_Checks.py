"""Regression checks for local ownership vs global gameplay-state vetoes."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent

class StateVetoPolicyChecks(unittest.TestCase):
    def read(self, name):
        return (ROOT / name).read_text(encoding="utf-8")

    def test_lab_effects_are_not_given_global_state_veto(self):
        source = self.read("FinalTest.py")
        self.assertIn("fx=lab.effects(now)", source)
        self.assertNotIn("lab.effects(now,self.engine.drive.driving", source)

    def test_stealth_completion_is_not_globally_vetoed(self):
        source = self.read("FinalTest.py")
        self.assertIn("stealth=lab.stealth.sample(now,self.engine)", source)
        self.assertNotIn("and not self.engine.special(now)", source)

    def test_animation_owned_platform_and_zipline_not_vetoed_by_combat(self):
        source = self.read("integration.py")
        self.assertIn("if (self.platform.live or (self.platform.gripped", source)
        self.assertIn("if 0<=t-self.actions.seen<=.24:", source)

    def test_max_owned_sprint_barge_not_vetoed_by_combat_or_occupancy(self):
        source = self.read("field08.py")
        barge = source.split("    def barge_contact",1)[1].split("    def contact_edge",1)[0]
        contact = source.split("    def contact_edge",1)[1].split("    def ",1)[0]
        self.assertNotIn("self.special(t)", barge + contact)
        self.assertNotIn("self.inside(t)", barge + contact)

    def test_vehicle_boost_still_requires_driver_occupancy(self):
        source = self.read("approved_actions.py")
        self.assertIn('driver_confirmed=(self.bailout.position=="driver")', source)
        self.assertIn("if driver_confirmed and eligible and vehicle_match:", source)

    def test_unarmed_combat_audio_keeps_local_context_guard(self):
        source = self.read("combat_design.py")
        self.assertIn("if not self._combat_context(t) or t<self.stealth_until or self.authored_claim(t):return", source)

if __name__ == "__main__":
    unittest.main()
