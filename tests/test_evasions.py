"""Red-first tests for the two red-team-confirmed evasion holes (see
docs/adr/0001-benford-screens.md addendum):

(A) Threshold-splitting with a WIDER invented-amount range ([4700,5000) vs the
    shipped [4950,5000)) evades all four original screens at identical tamper
    volume. This test is RED against the pre-fix codebase (no
    `threshold_proximity` screen, no wide-band generator) and must go GREEN
    once both exist and the screen catches it.

(B) Proportional salami-slicing (skim 0.1%-1% off every row) evades every
    screen here, including the fix for (A) -- it is not a threshold-adjacent
    pattern. This test asserts the HONEST boundary: the fixture exists, and
    every screen still reports CONFORMING. That honesty is the deliverable,
    not a bug -- see the ADR's "known coverage boundary" section.
"""
import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import screen
import synthesize


# covers: R4
class TestWideBandEvasionNowCaught(unittest.TestCase):
    """Evasion (A): same fraction/seed as the shipped tampered fixture, just a
    $300-wide invented-amount band instead of $50-wide."""

    def setUp(self):
        rows = synthesize.generate_tampered(
            low=synthesize.WIDE_TAMPER_LOW, high=synthesize.WIDE_TAMPER_HIGH
        )
        self.result = screen.run_screens(rows)

    def test_overall_verdict_flags_the_wide_band_fixture(self):
        self.assertEqual(self.result["overall_verdict"], "NON-CONFORMING-INVESTIGATE")

    def test_threshold_proximity_is_the_screen_that_catches_it(self):
        self.assertIn("threshold_proximity", self.result["flagged_screens"])

    def test_the_three_original_screens_still_conform_on_this_fixture(self):
        # Proves the closure is specifically from the new screen, not a
        # side-effect of re-tuning an existing one -- matches the red-team
        # finding that all four original screens report CONFORMING here.
        by_name = {s["screen"]: s["verdict"] for s in self.result["screens"]}
        self.assertEqual(by_name["first_digit"], "CONFORMING")
        self.assertEqual(by_name["first_two_digits"], "CONFORMING")
        self.assertEqual(by_name["duplicate_concentration"], "CONFORMING")
        self.assertEqual(by_name["round_number_excess"], "CONFORMING")


# covers: R5
class TestSalamiSlicingIsAHonestKnownLimitation(unittest.TestCase):
    """Evasion (B): proportional skim on every row. No deterministic screen in
    this module reliably catches it without a false-positive blowup (see ADR)
    -- this test asserts that honest boundary stays true, not that it's fixed."""

    def setUp(self):
        rows = synthesize.generate_salami()
        self.result = screen.run_screens(rows)

    def test_salami_fixture_evades_every_current_screen(self):
        self.assertEqual(self.result["overall_verdict"], "CONFORMING")
        self.assertEqual(self.result["flagged_screens"], [])

    def test_salami_fixture_is_actually_tampered_data(self):
        # Guard against a vacuous test: the fixture must differ from clean.
        clean_amounts = [r["amount"] for r in synthesize.generate_clean()]
        rows = synthesize.generate_salami()
        salami_amounts = [r["amount"] for r in rows]
        self.assertNotEqual(clean_amounts, salami_amounts)
        self.assertTrue(all(r["label"] == "SYNTHETIC-TAMPERED" for r in rows))


if __name__ == "__main__":
    unittest.main()
