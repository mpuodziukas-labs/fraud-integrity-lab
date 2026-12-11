"""MIN_RECORDS is derived, not chosen: pin the derivation independently of screen.py."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import screen

SPEC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "SPEC.md")


# covers: R7
class TestMinRecordsDerivation(unittest.TestCase):
    def test_value_is_smallest_n_giving_every_cell_expected_count_5(self):
        probs = [math.log10(1 + 1 / d) for d in range(10, 100)]
        self.assertEqual(len(probs), 90)
        smallest = min(probs)
        self.assertAlmostEqual(smallest, math.log10(100 / 99), places=12)  # cell 99
        n = screen.MIN_RECORDS
        self.assertEqual(n, 1146)
        self.assertTrue(all(n * p >= 5 for p in probs))  # every cell expects >= 5 at n
        self.assertLess((n - 1) * smallest, 5)  # and one fewer is not enough

    def test_spec_states_the_derivation(self):
        with open(SPEC) as f:
            spec = f.read()
        self.assertIn("`screen.MIN_RECORDS`", spec)
        self.assertIn("ceil(5 / log10(100/99)) = 1146", spec)


if __name__ == "__main__":
    unittest.main()
