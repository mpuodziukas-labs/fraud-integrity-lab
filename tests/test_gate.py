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


README = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "README.md")


class TestResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = os.path.join(cls.tmp.name, "receipts")
        cls.receipt = gate.run(out_dir=cls.out, fixtures_dir=os.path.join(cls.tmp.name, "fixtures"))
        cls.text = gate.render_results(cls.receipt)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_results_lines_state_counts_as_n_over_n(self):
        lines = self.text.splitlines()
        self.assertIn("ledger clean: rows=5000 planted=0/5000 flagged=0/5 overall=CONFORMING", lines)
        self.assertIn(
            "ledger tampered_salami: rows=5000 planted=5000/5000 flagged=0/5 overall=CONFORMING", lines
        )

    def test_screen_matrix_names_what_each_screen_misses(self):
        lines = self.text.splitlines()
        self.assertIn(
            "screen first_digit: caught 0/3 planted ledgers "
            "(tampered=pass tampered_wide=pass tampered_salami=pass) clean=pass",
            lines,
        )

    def test_results_state_planted_parameters_and_minimum(self):
        lines = self.text.splitlines()
        self.assertIn("planted band tampered: [4950.0, 5000.0)", lines)
        self.assertIn("planted band tampered_wide: [4700.0, 5000.0)", lines)
        self.assertIn("salami skim rate per row: [0.001, 0.01)", lines)
        self.assertIn("minimum ledger rows to screen: 1146", lines)

    def test_results_file_matches_render(self):
        with open(os.path.join(self.out, "RESULTS.md")) as f:
            self.assertEqual(f.read(), self.text + "\n")

    def test_two_runs_are_byte_identical(self):
        with tempfile.TemporaryDirectory() as d:
            gate.run(out_dir=os.path.join(d, "r"), fixtures_dir=os.path.join(d, "f"))
            for name in ("benford-run.json", "run-report.md", "RESULTS.md"):
                with open(os.path.join(d, "r", name), "rb") as a, open(os.path.join(self.out, name), "rb") as b:
                    self.assertEqual(a.read(), b.read(), name)

    def test_readme_numbers_table_values_are_lines_gate_prints(self):
        with open(README) as f:
            readme = f.read()
        self.assertIn("## Numbers you can rerun", readme)
        section = readme.split("## Numbers you can rerun", 1)[1].split("\n## ", 1)[0]
        printed = set(self.text.splitlines())
        checked = 0
        for row in section.splitlines():
            cells = [c.strip() for c in row.strip().strip("|").split("|")]
            if not row.startswith("|") or len(cells) < 4 or set(cells[0]) <= set("-: "):
                continue
            if cells[0] == "Figure":
                continue
            if "make test" in cells[3] or "make mutants" in cells[3]:
                continue
            value = cells[1].strip("`")
            self.assertIn(value, printed, f"README value not printed by gate: {value!r}")
            self.assertIn("synthetic", cells[2].lower())
            checked += 1
        self.assertGreaterEqual(checked, 8)


if __name__ == "__main__":
    unittest.main()
