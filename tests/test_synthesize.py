"""Red-first tests for synthesize.py: seeded deterministic ledger generation."""
import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import synthesize


# covers: R10, R11
class TestDeterminism(unittest.TestCase):
    def test_clean_ledger_is_deterministic(self):
        a = synthesize.generate_clean(n=500)
        b = synthesize.generate_clean(n=500)
        self.assertEqual(a, b)

    def test_tampered_ledger_is_deterministic(self):
        a = synthesize.generate_tampered(n=500)
        b = synthesize.generate_tampered(n=500)
        self.assertEqual(a, b)

    def test_clean_and_tampered_differ(self):
        clean = synthesize.generate_clean(n=500)
        tampered = synthesize.generate_tampered(n=500)
        self.assertNotEqual(clean, tampered)


# covers: R11
class TestLabels(unittest.TestCase):
    def test_clean_rows_labeled_synthetic(self):
        rows = synthesize.generate_clean(n=50)
        self.assertTrue(all(r["label"] == "SYNTHETIC-CLEAN" for r in rows))

    def test_tampered_rows_have_synthetic_labels_only(self):
        rows = synthesize.generate_tampered(n=500)
        labels = {r["label"] for r in rows}
        self.assertTrue(labels.issubset({"SYNTHETIC-CLEAN", "SYNTHETIC-TAMPERED"}))
        self.assertIn("SYNTHETIC-TAMPERED", labels)

    def test_row_count_matches_n(self):
        self.assertEqual(len(synthesize.generate_clean(n=500)), 500)
        self.assertEqual(len(synthesize.generate_tampered(n=500)), 500)


class TestBypassVariant(unittest.TestCase):
    def test_bypass_true_produces_no_tampered_labels(self):
        rows = synthesize.generate_tampered(n=500, bypass=True)
        labels = {r["label"] for r in rows}
        self.assertNotIn("SYNTHETIC-TAMPERED", labels)

    def test_bypass_true_equals_clean_amounts(self):
        # bypass must reuse the exact same base amounts as generate_clean (same seed),
        # proving the tampered fixture's detection isn't from a different base population.
        clean = synthesize.generate_clean(n=500)
        bypassed = synthesize.generate_tampered(n=500, bypass=True)
        clean_amounts = [r["amount"] for r in clean]
        bypassed_amounts = [r["amount"] for r in bypassed]
        self.assertEqual(clean_amounts, bypassed_amounts)


class TestWideBandVariant(unittest.TestCase):
    def test_wide_band_is_deterministic(self):
        a = synthesize.generate_tampered(n=500, low=synthesize.WIDE_TAMPER_LOW, high=synthesize.WIDE_TAMPER_HIGH)
        b = synthesize.generate_tampered(n=500, low=synthesize.WIDE_TAMPER_LOW, high=synthesize.WIDE_TAMPER_HIGH)
        self.assertEqual(a, b)

    def test_wide_band_uses_same_base_population_as_narrow(self):
        # Same seed/tamper_fraction/indices -- only the invented-amount range
        # differs, proving the evasion isn't from a different base population.
        narrow = synthesize.generate_tampered(n=500)
        wide = synthesize.generate_tampered(n=500, low=synthesize.WIDE_TAMPER_LOW, high=synthesize.WIDE_TAMPER_HIGH)
        narrow_clean_ids = {r["id"] for r in narrow if r["label"] == "SYNTHETIC-CLEAN"}
        wide_clean_ids = {r["id"] for r in wide if r["label"] == "SYNTHETIC-CLEAN"}
        self.assertEqual(narrow_clean_ids, wide_clean_ids)

    def test_wide_band_amounts_stay_in_declared_range(self):
        rows = synthesize.generate_tampered(low=synthesize.WIDE_TAMPER_LOW, high=synthesize.WIDE_TAMPER_HIGH)
        tampered = [r["amount"] for r in rows if r["label"] == "SYNTHETIC-TAMPERED"]
        self.assertTrue(tampered)
        self.assertTrue(all(synthesize.WIDE_TAMPER_LOW <= a <= synthesize.WIDE_TAMPER_HIGH for a in tampered))


class TestSalamiGenerator(unittest.TestCase):
    def test_salami_is_deterministic(self):
        a = synthesize.generate_salami(n=500)
        b = synthesize.generate_salami(n=500)
        self.assertEqual(a, b)

    def test_salami_touches_every_row(self):
        rows = synthesize.generate_salami(n=500)
        self.assertEqual(len(rows), 500)
        self.assertTrue(all(r["label"] == "SYNTHETIC-TAMPERED" for r in rows))

    def test_salami_amounts_are_strictly_less_than_base(self):
        base = [r["amount"] for r in synthesize.generate_clean(n=500)]
        salami = [r["amount"] for r in synthesize.generate_salami(n=500)]
        self.assertTrue(all(s <= b for s, b in zip(salami, base)))
        self.assertTrue(any(s < b for s, b in zip(salami, base)))


class TestCsvWrite(unittest.TestCase):
    def test_write_csv_roundtrip(self):
        import csv
        import tempfile

        rows = synthesize.generate_clean(n=20)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "out.csv")
            synthesize.write_csv(rows, path)
            with open(path, newline="") as f:
                reader = csv.DictReader(f)
                read_rows = list(reader)
            self.assertEqual(len(read_rows), 20)
            self.assertEqual(read_rows[0]["label"], "SYNTHETIC-CLEAN")


if __name__ == "__main__":
    unittest.main()
