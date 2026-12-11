"""Red-first tests for screen.py: the four screens + overall verdict, run over
the actual synthesize.py fixtures (empirically tuned split — see synthesize.py
comment and docs/adr/0001-benford-screens.md)."""
import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import screen
import synthesize


# covers: R1
class TestIndividualScreens(unittest.TestCase):
    def setUp(self):
        self.clean_amounts = [r["amount"] for r in synthesize.generate_clean()]
        self.tampered_amounts = [r["amount"] for r in synthesize.generate_tampered()]

    def test_duplicate_concentration_conforming_on_clean(self):
        r = screen.duplicate_concentration_screen(self.clean_amounts)
        self.assertEqual(r["verdict"], "CONFORMING")

    def test_duplicate_concentration_flags_tampered(self):
        r = screen.duplicate_concentration_screen(self.tampered_amounts)
        self.assertEqual(r["verdict"], "NON-CONFORMING-INVESTIGATE")

    def test_round_number_excess_conforming_on_both(self):
        # The planted pattern here does not stuff round hundreds — this screen is
        # a complementary check, not guaranteed to fire on every fraud shape.
        self.assertEqual(screen.round_number_excess_screen(self.clean_amounts)["verdict"], "CONFORMING")
        self.assertEqual(screen.round_number_excess_screen(self.tampered_amounts)["verdict"], "CONFORMING")

    def test_benford_first_digit_conforming_on_both(self):
        # The planted pattern is designed to evade the coarse first-digit test.
        self.assertEqual(screen.benford_first_digit_screen(self.clean_amounts)["verdict"], "CONFORMING")
        self.assertEqual(screen.benford_first_digit_screen(self.tampered_amounts)["verdict"], "CONFORMING")

    def test_benford_first_two_digit_conforming_on_clean_flags_tampered(self):
        self.assertEqual(screen.benford_first_two_digit_screen(self.clean_amounts)["verdict"], "CONFORMING")
        self.assertEqual(
            screen.benford_first_two_digit_screen(self.tampered_amounts)["verdict"],
            "NON-CONFORMING-INVESTIGATE",
        )

    # covers: R4
    def test_threshold_proximity_conforming_on_clean_flags_narrow_and_wide_tampered(self):
        wide_amounts = [
            r["amount"]
            for r in synthesize.generate_tampered(low=synthesize.WIDE_TAMPER_LOW, high=synthesize.WIDE_TAMPER_HIGH)
        ]
        self.assertEqual(screen.threshold_proximity_screen(self.clean_amounts)["verdict"], "CONFORMING")
        self.assertEqual(
            screen.threshold_proximity_screen(self.tampered_amounts)["verdict"],
            "NON-CONFORMING-INVESTIGATE",
        )
        self.assertEqual(screen.threshold_proximity_screen(wide_amounts)["verdict"], "NON-CONFORMING-INVESTIGATE")

    def test_threshold_proximity_flags_the_5000_threshold_specifically(self):
        wide_amounts = [
            r["amount"]
            for r in synthesize.generate_tampered(low=synthesize.WIDE_TAMPER_LOW, high=synthesize.WIDE_TAMPER_HIGH)
        ]
        result = screen.threshold_proximity_screen(wide_amounts)
        by_threshold = {t["threshold"]: t for t in result["thresholds"]}
        self.assertTrue(by_threshold[5000.0]["flagged"])
        self.assertFalse(by_threshold[1000.0]["flagged"])
        self.assertFalse(by_threshold[10000.0]["flagged"])


class TestRunScreens(unittest.TestCase):
    # covers: R2
    def test_clean_ledger_overall_conforming(self):
        rows = synthesize.generate_clean()
        result = screen.run_screens(rows)
        self.assertEqual(result["overall_verdict"], "CONFORMING")
        self.assertEqual(result["flagged_screens"], [])

    # covers: R3
    def test_tampered_ledger_overall_non_conforming_names_screens(self):
        rows = synthesize.generate_tampered()
        result = screen.run_screens(rows)
        self.assertEqual(result["overall_verdict"], "NON-CONFORMING-INVESTIGATE")
        self.assertIn("first_two_digits", result["flagged_screens"])
        self.assertIn("duplicate_concentration", result["flagged_screens"])
        self.assertIn("threshold_proximity", result["flagged_screens"])
        self.assertNotIn("first_digit", result["flagged_screens"])

    # covers: R8
    def test_verdict_never_uses_the_word_fraud(self):
        rows = synthesize.generate_tampered()
        result = screen.run_screens(rows)
        import json

        blob = json.dumps(result).lower()
        self.assertNotIn("fraud", blob)


if __name__ == "__main__":
    unittest.main()
