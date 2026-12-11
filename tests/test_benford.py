"""Red-first tests for benford.py: expected distributions, MAD, chi-square, Nigrini bands."""
import math
import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import benford


class TestExpectedDistributions(unittest.TestCase):
    def test_first_digit_expected_sums_to_one(self):
        dist = benford.expected_first_digit()
        self.assertEqual(sorted(dist.keys()), [str(d) for d in range(1, 10)])
        self.assertAlmostEqual(sum(dist.values()), 1.0, places=9)

    def test_first_digit_expected_known_value(self):
        dist = benford.expected_first_digit()
        # Benford's law: P(1) = log10(2) ~= 0.30103
        self.assertAlmostEqual(dist["1"], math.log10(2), places=6)
        self.assertAlmostEqual(dist["9"], math.log10(1 + 1 / 9), places=6)

    def test_first_two_digit_expected_sums_to_one(self):
        dist = benford.expected_first_two_digits()
        self.assertEqual(len(dist), 90)
        self.assertAlmostEqual(sum(dist.values()), 1.0, places=9)

    def test_first_two_digit_expected_known_value(self):
        dist = benford.expected_first_two_digits()
        self.assertAlmostEqual(dist["10"], math.log10(1 + 1 / 10), places=6)


class TestDigitExtraction(unittest.TestCase):
    def test_first_digit_basic(self):
        self.assertEqual(benford.first_digit(4523.10), "4")
        self.assertEqual(benford.first_digit(0.0453), "4")
        self.assertEqual(benford.first_digit(999), "9")
        self.assertEqual(benford.first_digit(100), "1")

    def test_first_digit_ignores_sign_and_zero(self):
        self.assertEqual(benford.first_digit(-452), "4")
        self.assertIsNone(benford.first_digit(0))

    def test_first_two_digits_basic(self):
        self.assertEqual(benford.first_two_digits(4523.10), "45")
        self.assertEqual(benford.first_two_digits(0.0453), "45")
        self.assertEqual(benford.first_two_digits(9.9), "99")
        self.assertEqual(benford.first_two_digits(1.0), None)  # single significant digit


class TestMAD(unittest.TestCase):
    def test_mad_zero_for_perfect_conformity(self):
        expected = {"1": 0.5, "2": 0.5}
        observed = {"1": 0.5, "2": 0.5}
        self.assertAlmostEqual(benford.mean_absolute_deviation(observed, expected), 0.0, places=9)

    def test_mad_known_example(self):
        expected = {"1": 0.6, "2": 0.4}
        observed = {"1": 0.5, "2": 0.5}
        # MAD = (|0.5-0.6| + |0.5-0.4|) / 2 = 0.1
        self.assertAlmostEqual(benford.mean_absolute_deviation(observed, expected), 0.1, places=9)


class TestChiSquare(unittest.TestCase):
    def test_chi_square_zero_for_perfect_conformity(self):
        expected_counts = {"1": 50.0, "2": 50.0}
        observed_counts = {"1": 50, "2": 50}
        self.assertAlmostEqual(benford.chi_square_statistic(observed_counts, expected_counts), 0.0, places=9)

    def test_chi_square_known_example(self):
        expected_counts = {"1": 50.0, "2": 50.0}
        observed_counts = {"1": 60, "2": 40}
        # chi2 = (10^2/50) + (10^2/50) = 2 + 2 = 4
        self.assertAlmostEqual(benford.chi_square_statistic(observed_counts, expected_counts), 4.0, places=9)


class TestNigriniBand(unittest.TestCase):
    def test_first_digit_bands(self):
        self.assertEqual(benford.nigrini_band(0.003, test="first_digit"), "close conformity")
        self.assertEqual(benford.nigrini_band(0.009, test="first_digit"), "acceptable conformity")
        self.assertEqual(benford.nigrini_band(0.013, test="first_digit"), "marginally acceptable conformity")
        self.assertEqual(benford.nigrini_band(0.02, test="first_digit"), "nonconformity")

    def test_first_two_digit_bands(self):
        self.assertEqual(benford.nigrini_band(0.0008, test="first_two_digits"), "close conformity")
        self.assertEqual(benford.nigrini_band(0.0015, test="first_two_digits"), "acceptable conformity")
        self.assertEqual(benford.nigrini_band(0.002, test="first_two_digits"), "marginally acceptable conformity")
        self.assertEqual(benford.nigrini_band(0.003, test="first_two_digits"), "nonconformity")


# covers: R1
class TestRunTest(unittest.TestCase):
    def test_run_first_digit_test_on_benford_conforming_data(self):
        # amounts already distributed per Benford's law counts (scaled to ints for simplicity)
        amounts = []
        expected = benford.expected_first_digit()
        n = 10000
        for d, p in expected.items():
            amounts.extend([int(d) * 100] * round(p * n))
        result = benford.run_first_digit_test(amounts)
        self.assertEqual(result["band"], "close conformity")
        self.assertEqual(result["verdict"], "CONFORMING")

    def test_run_first_digit_test_flags_chi_square_nonconformity_even_with_low_mad(self):
        # A concentrated spike large enough to blow the chi-square critical value
        # but too small to move MAD out of "close conformity" must still flag
        # NON-CONFORMING-INVESTIGATE — chi-square is a co-equal trigger, not MAD-only.
        amounts = []
        expected = benford.expected_first_digit()
        n = 10000
        for d, p in expected.items():
            amounts.extend([int(d) * 100] * round(p * n))
        amounts.extend([400] * 150)  # spike digit '4'
        result = benford.run_first_digit_test(amounts)
        self.assertGreater(result["chi_square"], benford.CHI_SQUARE_CRITICAL["first_digit"])
        self.assertEqual(result["verdict"], "NON-CONFORMING-INVESTIGATE")


class TestChiSquareCritical(unittest.TestCase):
    def test_critical_values_are_standard_table_values(self):
        # alpha=0.05, df=8 (first-digit, 9 cells) and df=89 (first-two-digits, 90
        # cells) — standard chi-square distribution table values, cited as
        # convention (same treatment as the Nigrini MAD bands).
        self.assertAlmostEqual(benford.CHI_SQUARE_CRITICAL["first_digit"], 15.5073, places=3)
        self.assertAlmostEqual(benford.CHI_SQUARE_CRITICAL["first_two_digits"], 112.022, places=2)


if __name__ == "__main__":
    unittest.main()
