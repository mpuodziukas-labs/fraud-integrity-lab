"""Red-first tests for gate.py's typed checks (mirrors ds-decision-lab's
test_demoN_gate.py convention: exercise the check functions directly, not
just the CLI)."""
import sys
import os
import re
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gate


def _conforming(overall="CONFORMING", flagged=None):
    return {"overall_verdict": overall, "flagged_screens": flagged or []}


# covers: R2
class TestCheckClean(unittest.TestCase):
    def test_conforming_passes(self):
        gate.check_clean(_conforming())  # must not raise

    def test_non_conforming_is_rejected(self):
        with self.assertRaises(gate.UnexpectedVerdictError):
            gate.check_clean(_conforming("NON-CONFORMING-INVESTIGATE", ["duplicate_concentration"]))


# covers: R3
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


# covers: R4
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


# covers: R5
class TestCheckSalami(unittest.TestCase):
    def test_conforming_passes(self):
        gate.check_salami(_conforming())  # must not raise

    def test_non_conforming_is_rejected(self):
        with self.assertRaises(gate.UnexpectedVerdictError):
            gate.check_salami(_conforming("NON-CONFORMING-INVESTIGATE", ["threshold_proximity"]))


# covers: R2, R3, R4, R5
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

ADR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "adr", "0001-benford-screens.md")
TESTS_DIR = os.path.dirname(os.path.abspath(__file__))


def discovered_test_count():
    """What `make test` (unittest discover -s tests) will report as `Ran N tests`."""
    return unittest.defaultTestLoader.discover(TESTS_DIR).countTestCases()


def readme_problems(readme, printed, n_tests):
    """Rows of the README 'Numbers you can rerun' table that do not match the gate or the test count."""
    section = readme.split("## Numbers you can rerun", 1)[1].split("\n## ", 1)[0]
    problems = []
    checked = 0
    for row in section.splitlines():
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        if not row.startswith("|") or len(cells) < 4 or set(cells[0]) <= set("-: "):
            continue
        if cells[0] == "Figure":
            continue
        value = cells[1].strip("`")
        if cells[3] == "`make test`":
            if value != f"Ran {n_tests} tests":
                problems.append(f"test count row {value!r} != 'Ran {n_tests} tests'")
            checked += 1
            continue
        if cells[3] == "`make mutants`":
            continue
        if value not in printed:
            problems.append(f"README value not printed by gate: {value!r}")
        if "synthetic" not in cells[2].lower():
            problems.append(f"row not labeled synthetic: {value!r}")
        checked += 1
    if checked < 8:
        problems.append(f"only {checked} rows checked")
    return problems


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

    # covers: R2, R5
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

    # covers: R7
    def test_results_state_planted_parameters_and_minimum(self):
        lines = self.text.splitlines()
        self.assertIn("planted band tampered: [4950.0, 5000.0)", lines)
        self.assertIn("planted band tampered_wide: [4700.0, 5000.0)", lines)
        self.assertIn("salami skim rate per row: [0.001, 0.01)", lines)
        self.assertIn("minimum ledger rows to screen: 1146", lines)

    def test_results_file_matches_render(self):
        with open(os.path.join(self.out, "RESULTS.md")) as f:
            self.assertEqual(f.read(), self.text + "\n")

    # covers: R10
    def test_two_runs_are_byte_identical(self):
        with tempfile.TemporaryDirectory() as d:
            gate.run(out_dir=os.path.join(d, "r"), fixtures_dir=os.path.join(d, "f"))
            for name in ("benford-run.json", "run-report.md", "RESULTS.md"):
                with open(os.path.join(d, "r", name), "rb") as a, open(os.path.join(self.out, name), "rb") as b:
                    self.assertEqual(a.read(), b.read(), name)

    # covers: R9
    def test_adr_figures_are_printed_by_gate(self):
        printed = self.text.splitlines()
        self.assertIn("first_two_digits expected share of cell 49: 0.88%", printed)
        self.assertIn(
            "last_cent_digit chi2 clean/tampered_salami: 10.36 / 3.98 (critical 16.92, df 9, not a shipped screen)",
            printed,
        )
        with open(ADR) as f:
            adr = f.read()
        self.assertIn("0.88%", adr)
        self.assertIn("`first_two_digits expected share of cell 49`", adr)
        self.assertIn("10.36", adr)
        self.assertIn("3.98", adr)
        self.assertIn("`last_cent_digit chi2`", adr)

    # covers: R9
    def test_readme_numbers_table_values_are_lines_gate_prints(self):
        with open(README) as f:
            readme = f.read()
        self.assertEqual(readme_problems(readme, set(self.text.splitlines()), discovered_test_count()), [])

    # covers: R9
    def test_readme_wrong_test_count_fails_in_temp_copy(self):
        with open(README) as f:
            readme = f.read()
        n = discovered_test_count()
        self.assertIn(f"`Ran {n} tests`", readme)
        wrong = readme.replace(f"`Ran {n} tests`", f"`Ran {n - 1} tests`")
        with tempfile.TemporaryDirectory() as d:
            copy = os.path.join(d, "README.md")
            with open(copy, "w") as f:
                f.write(wrong)
            with open(copy) as f:
                planted = f.read()
        problems = readme_problems(planted, set(self.text.splitlines()), n)
        self.assertEqual(len(problems), 1)
        self.assertIn("test count", problems[0])

    # covers: R9
    def test_readme_headline_block_lines_are_printed_by_gate(self):
        with open(README) as f:
            readme = f.read()
        head = readme.split("## Numbers you can rerun", 1)[1].split("\n## ", 1)[0]
        self.assertIn("### What it catches and what it provably misses", head)
        # the headline block comes before the table
        self.assertLess(head.index("### What it catches"), head.index("| Figure |"))
        block = head.split("### What it catches and what it provably misses", 1)[1].split("| Figure |", 1)[0]
        spans = re.findall(r"`([^`]+)`", block)
        quoted = [s for s in spans if s.startswith(("screen ", "ledger "))]
        printed = set(self.text.splitlines())
        self.assertGreaterEqual(len(quoted), 4)
        for s in quoted:
            self.assertIn(s, printed)
        self.assertIn("`python3 gate.py`", block)

    # covers: R9
    def test_readme_scope_and_wording(self):
        with open(README) as f:
            lines = f.read().splitlines()
        first = " ".join(lines[:6])
        self.assertIn("integrity screens on synthetic ledgers", first)
        self.assertIn("not a fraud-detection product", first)
        text = "\n".join(lines)
        self.assertNotIn("by design", text)
        self.assertNotIn("not reproduced by a command", text)
        self.assertIn("do not catch the threshold-evasion patterns", text)

if __name__ == "__main__":
    unittest.main()
