"""Structural claims in SPEC.md that need their own assertion: mutant count and stdlib-only."""
import ast
import glob
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import mutation_check

NETWORK = {"socket", "urllib", "http", "ssl", "ftplib", "smtplib", "requests"}


def _imports(path):
    with open(path) as f:
        tree = ast.parse(f.read())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return names


class TestMutantCount(unittest.TestCase):
    # covers: R12
    def test_ten_unique_named_code_mutants_and_readme_quotes_ten(self):
        names = [m[0] for m in mutation_check.MUTANTS]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(names), 10)
        with open(os.path.join(ROOT, "README.md")) as f:
            self.assertIn("`code mutants killed 10/10`", f.read())


class TestStdlibOnlyNoNetwork(unittest.TestCase):
    # covers: R13
    def test_every_import_is_stdlib_or_local_and_none_is_a_network_module(self):
        files = sorted(glob.glob(os.path.join(ROOT, "*.py")) + glob.glob(os.path.join(ROOT, "tests", "*.py"))
                       + glob.glob(os.path.join(ROOT, "tools", "*.py")))
        self.assertGreaterEqual(len(files), 15)
        local = {os.path.splitext(os.path.basename(p))[0] for p in files} | {"tests"}
        for path in files:
            for name in _imports(path):
                self.assertTrue(name in sys.stdlib_module_names or name in local, (path, name))
                self.assertNotIn(name, NETWORK, (path, name))


if __name__ == "__main__":
    unittest.main()
