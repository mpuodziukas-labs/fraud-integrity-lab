"""Edge ledgers and exact-boundary cases. Empty and one-row ledgers must be
refused loudly (never a silent verdict), and each strict comparison in the
screens is pinned at its exact boundary so an off-by-one or flipped operator
is caught (see mutation_check.py, which names the test that kills each
mutant)."""
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import screen
import synthesize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _rows(amounts):
    return [{"id": i, "amount": a, "label": "SYNTHETIC-CLEAN"} for i, a in enumerate(amounts)]


# covers: R6
class TestRefuseInsufficientLedgers(unittest.TestCase):
    def test_empty_ledger_is_refused(self):
        with self.assertRaises(screen.InsufficientDataError):
            screen.run_screens([])

    def test_one_row_ledger_is_refused(self):
        with self.assertRaises(screen.InsufficientDataError):
            screen.run_screens(_rows([12.5]))

    def test_error_is_a_value_error_and_names_the_minimum(self):
        with self.assertRaises(ValueError) as cm:
            screen.run_screens([])
        self.assertIn(str(screen.MIN_RECORDS), str(cm.exception))

    def test_one_below_minimum_is_refused(self):
        rows = synthesize.generate_clean(n=screen.MIN_RECORDS - 1)
        with self.assertRaises(screen.InsufficientDataError):
            screen.run_screens(rows)

    def test_exactly_minimum_is_screened(self):
        rows = synthesize.generate_clean(n=screen.MIN_RECORDS)
        result = screen.run_screens(rows)
        self.assertEqual(result["n_records"], screen.MIN_RECORDS)


# covers: R6
class TestCliRefusesInsufficientLedgers(unittest.TestCase):
    def _run_cli(self, text):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "ledger.csv")
            with open(path, "w", newline="") as f:
                f.write(text)
            return subprocess.run(
                [sys.executable, os.path.join(ROOT, "screen.py"), path],
                capture_output=True, text=True, cwd=ROOT,
            )

    def test_zero_byte_file_exits_nonzero_with_clear_message(self):
        p = self._run_cli("")
        self.assertEqual(p.returncode, 1)
        self.assertIn("REFUSED", p.stderr)
        self.assertEqual(p.stdout, "")

    def test_header_only_file_exits_nonzero(self):
        p = self._run_cli("id,amount,label\n")
        self.assertEqual(p.returncode, 1)
        self.assertIn("REFUSED", p.stderr)
        self.assertEqual(p.stdout, "")

    def test_one_row_file_exits_nonzero(self):
        p = self._run_cli("id,amount,label\n0,12.5,SYNTHETIC-CLEAN\n")
        self.assertEqual(p.returncode, 1)
        self.assertIn("REFUSED", p.stderr)
        self.assertEqual(p.stdout, "")


# covers: R1
class TestExactBoundaries(unittest.TestCase):
    def test_duplicate_share_equal_to_threshold_is_conforming(self):
        amounts = [1.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0]  # 2/10 == 0.2
        r = screen.duplicate_concentration_screen(amounts, threshold=0.2)
        self.assertEqual(r["verdict"], "CONFORMING")

    def test_duplicate_share_above_threshold_is_flagged(self):
        amounts = [1.0, 1.0, 1.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0]  # 3/10 > 0.2
        r = screen.duplicate_concentration_screen(amounts, threshold=0.2)
        self.assertEqual(r["verdict"], "NON-CONFORMING-INVESTIGATE")

    def test_round_share_equal_to_threshold_is_conforming(self):
        amounts = [100.0, 200.0, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5]  # 2/10 == 0.2
        r = screen.round_number_excess_screen(amounts, threshold=0.2)
        self.assertEqual(r["verdict"], "CONFORMING")

    def test_round_share_above_threshold_is_flagged(self):
        amounts = [100.0, 200.0, 300.0, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5]  # 3/10 > 0.2
        r = screen.round_number_excess_screen(amounts, threshold=0.2)
        self.assertEqual(r["verdict"], "NON-CONFORMING-INVESTIGATE")

    def test_proximity_ratio_equal_to_limit_is_conforming(self):
        # T=5000, band=300: control [4400,4700), proximity [4700,5000).
        amounts = [4500.0] * 10 + [4800.0] * 15  # ratio 15/10 == 1.5
        r = screen.threshold_proximity_screen(amounts, thresholds=(5000.0,))
        self.assertEqual(r["verdict"], "CONFORMING")

    def test_amount_exactly_at_threshold_is_outside_proximity_window(self):
        amounts = [4500.0] * 10 + [4800.0] * 15 + [5000.0] * 5
        r = screen.threshold_proximity_screen(amounts, thresholds=(5000.0,))
        self.assertEqual(r["thresholds"][0]["proximity_count"], 15)
        self.assertEqual(r["verdict"], "CONFORMING")

    def test_control_window_with_exactly_min_control_points_is_evaluated(self):
        amounts = [4500.0] * screen.THRESHOLD_PROXIMITY_MIN_CONTROL + [4800.0] * 8  # ratio 1.6
        r = screen.threshold_proximity_screen(amounts, thresholds=(5000.0,))
        self.assertIsNotNone(r["thresholds"][0]["ratio"])
        self.assertEqual(r["verdict"], "NON-CONFORMING-INVESTIGATE")

    def test_control_window_below_min_control_is_skipped_not_flagged(self):
        amounts = [4500.0] * (screen.THRESHOLD_PROXIMITY_MIN_CONTROL - 1) + [4800.0] * 50
        r = screen.threshold_proximity_screen(amounts, thresholds=(5000.0,))
        self.assertIsNone(r["thresholds"][0]["ratio"])
        self.assertEqual(r["verdict"], "CONFORMING")


if __name__ == "__main__":
    unittest.main()
