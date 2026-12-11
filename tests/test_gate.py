"""Red-first tests for gate.py's typed checks (mirrors ds-decision-lab's
test_demoN_gate.py convention: exercise the check functions directly, not
just the CLI)."""
import sys
import os
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gate


def _conforming(overall="CONFORMING", flagged=None):
    return {"overall_verdict": overall, "flagged_screens": flagged or []}


class TestCheckClean(unittest.TestCase):
    def test_conforming_passes(self):
        gate.check_clean(_conforming())  # must not raise

    def test_non_conforming_is_rejected(self):
        with self.assertRaises(gate.UnexpectedVerdictError):
            gate.check_clean(_conforming("NON-CONFORMING-INVESTIGATE", ["duplicate_concentration"]))


class TestCheckTampered(unittest.TestCase):
    def test_expected_flags_pass(self):
        gate.check_tampered(
            _conforming(
                "NON-CONFORMING-INVESTIGATE",
                ["first_two_digits", "duplicate_concentration", "threshold_proximity"],
            )
        )  # must not raise

    def test_conforming_is_rejected(self):
        with self.assertRaises(gate.UnexpectedVerdictError):
            gate.check_tampered(_conforming())

    def test_missing_expected_screen_is_rejected(self):
        with self.assertRaises(gate.UnexpectedVerdictError):
            gate.check_tampered(_conforming("NON-CONFORMING-INVESTIGATE", ["duplicate_concentration"]))

    def test_first_digit_flag_is_rejected_as_design_drift(self):
        with self.assertRaises(gate.UnexpectedVerdictError):
            gate.check_tampered(
                _conforming(
                    "NON-CONFORMING-INVESTIGATE",
                    ["first_digit", "first_two_digits", "duplicate_concentration"],
                )
            )


class TestCheckTamperedWide(unittest.TestCase):
    def test_threshold_proximity_only_passes(self):
        gate.check_tampered_wide(_conforming("NON-CONFORMING-INVESTIGATE", ["threshold_proximity"]))  # no raise

    def test_conforming_is_rejected(self):
        with self.assertRaises(gate.UnexpectedVerdictError):
            gate.check_tampered_wide(_conforming())

    def test_extra_flagged_screen_is_rejected(self):
        # closure must be EXACTLY threshold_proximity, not a side-effect of
        # some other screen re-tuning.
        with self.assertRaises(gate.UnexpectedVerdictError):
            gate.check_tampered_wide(
                _conforming("NON-CONFORMING-INVESTIGATE", ["threshold_proximity", "duplicate_concentration"])
            )


class TestCheckSalami(unittest.TestCase):
    def test_conforming_passes(self):
        gate.check_salami(_conforming())  # must not raise

    def test_non_conforming_is_rejected(self):
        with self.assertRaises(gate.UnexpectedVerdictError):
            gate.check_salami(_conforming("NON-CONFORMING-INVESTIGATE", ["threshold_proximity"]))


class TestRunEndToEnd(unittest.TestCase):
    def test_run_produces_expected_receipt_shape(self):
        with tempfile.TemporaryDirectory() as d:
            receipt = gate.run(
                out_dir=os.path.join(d, "receipts"),
                fixtures_dir=os.path.join(d, "fixtures"),
            )
            self.assertTrue(os.path.isfile(os.path.join(d, "receipts", "benford-run.json")))
        self.assertEqual(receipt["clean"]["overall_verdict"], "CONFORMING")
        self.assertEqual(receipt["tampered"]["overall_verdict"], "NON-CONFORMING-INVESTIGATE")
        self.assertEqual(receipt["tampered_wide"]["overall_verdict"], "NON-CONFORMING-INVESTIGATE")
        self.assertEqual(receipt["tampered_wide"]["flagged_screens"], ["threshold_proximity"])
        self.assertEqual(receipt["tampered_salami"]["overall_verdict"], "CONFORMING")


if __name__ == "__main__":
    unittest.main()
