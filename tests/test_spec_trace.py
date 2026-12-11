"""SPEC.md traceability: every requirement is covered by a tagged test."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestSpecTrace(unittest.TestCase):
    # covers: R14
    def test_every_spec_requirement_is_covered(self):
        p = subprocess.run(
            [sys.executable, "tools/spec_trace.py", "SPEC.md", "tests"],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("spec-trace: GREEN requirements covered", p.stdout)


if __name__ == "__main__":
    unittest.main()
