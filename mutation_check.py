"""Mutation-proof check for screen.py. Two independent proofs:

1. The narrow ($50-wide) tampered fixture is caught by THREE screens now
   (first_two_digits, duplicate_concentration, threshold_proximity) --
   monkeypatches all three to no-op IN-MEMORY (never touches screen.py on
   disk), reruns the fixture, and proves the gate would have silently passed
   the planted threshold-splitting pattern if all three were disabled.

2. The widened ($300-wide) tampered fixture is a red-team-confirmed evasion
   of the three ORIGINAL screens -- it is caught ONLY by threshold_proximity.
   Monkeypatching just that one screen to no-op reproduces the pre-fix
   evasion: proves threshold_proximity specifically is load-bearing on this
   fixture, not incidental.

3. Named code mutants: each mutant edits one line of the real source in a
scratch copy of the repo (never the working tree), reruns the whole unittest
suite there, and must be killed by the NAMED test (that test must be among the
failures). A control run on the unmutated copy must pass with a nonzero test
count, so a green suite cannot be vacuous. Any mutant that survives, or is
killed only by some other test, exits nonzero.

Proofs 1 and 2 restore the real screens afterward and confirm detection returns.
Non-vacuous proof the tampered fixtures are load-bearing on the named
screens -- mirrors ds-decision-lab's engine/mutation_check.py pattern.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

import screen
import synthesize

ROOT = os.path.dirname(os.path.abspath(__file__))


def _noop(name):
    def _fn(amounts):
        return {"screen": name, "verdict": "CONFORMING", "_mutated": True}
    return _fn


def _run_mutation_case(label, rows, mutate_names):
    # screen.py names its functions inconsistently (e.g. benford_first_two_digit_screen
    # vs duplicate_concentration_screen) -- resolve by explicit attribute name.
    attr_names = {
        "first_two_digits": "benford_first_two_digit_screen",
        "duplicate_concentration": "duplicate_concentration_screen",
        "threshold_proximity": "threshold_proximity_screen",
    }
    originals = {name: getattr(screen, attr_names[name]) for name in mutate_names}

    baseline = screen.run_screens(rows)
    if baseline["overall_verdict"] != "NON-CONFORMING-INVESTIGATE":
        print(f"[mutation-check] FAIL ({label}): baseline did not catch fixture")
        return False
    print(f"[mutation-check] {label} baseline (screens ON): correctly flagged "
          f"NON-CONFORMING-INVESTIGATE via {baseline['flagged_screens']}")

    for name in mutate_names:
        setattr(screen, attr_names[name], _noop(name))
    try:
        mutated = screen.run_screens(rows)
        if mutated["overall_verdict"] == "CONFORMING":
            print(f"[mutation-check] {label} MUTATED ({mutate_names} disabled): fixture "
                  "silently PASSED as CONFORMING. RED state: proves those screens are "
                  "load-bearing, not vacuous.")
            had_teeth = True
        else:
            print(f"[mutation-check] {label} MUTATED but still flagged "
                  f"{mutated['flagged_screens']} -- named screens are NOT the thing "
                  "catching this fixture (vacuous test). FAIL.")
            had_teeth = False
    finally:
        for name in mutate_names:
            setattr(screen, attr_names[name], originals[name])

    restored = screen.run_screens(rows)
    if restored["overall_verdict"] != "NON-CONFORMING-INVESTIGATE":
        print(f"[mutation-check] FAIL ({label}): did not catch fixture after restore")
        return False
    print(f"[mutation-check] {label} restored (screens ON): correctly flagged "
          f"NON-CONFORMING-INVESTIGATE again via {restored['flagged_screens']}")

    return had_teeth


# (name, file, exact text, replacement, killing test as Class.method)
MUTANTS = [
    ("duplicate-threshold-off-by-one", "screen.py",
     'fraction = max_count / n if n else 0.0\n    verdict = "NON-CONFORMING-INVESTIGATE" if fraction > threshold',
     'fraction = max_count / n if n else 0.0\n    verdict = "NON-CONFORMING-INVESTIGATE" if fraction >= threshold',
     "TestExactBoundaries.test_duplicate_share_equal_to_threshold_is_conforming"),
    ("round-number-comparison-flipped", "screen.py",
     'fraction = round_count / n if n else 0.0\n    verdict = "NON-CONFORMING-INVESTIGATE" if fraction > threshold',
     'fraction = round_count / n if n else 0.0\n    verdict = "NON-CONFORMING-INVESTIGATE" if fraction < threshold',
     "TestExactBoundaries.test_round_share_above_threshold_is_flagged"),
    ("proximity-ratio-off-by-one", "screen.py",
     "flagged = ratio > ratio_threshold", "flagged = ratio >= ratio_threshold",
     "TestExactBoundaries.test_proximity_ratio_equal_to_limit_is_conforming"),
    ("proximity-ratio-comparison-flipped", "screen.py",
     "flagged = ratio > ratio_threshold", "flagged = ratio < ratio_threshold",
     "TestIndividualScreens.test_threshold_proximity_flags_the_5000_threshold_specifically"),
    ("proximity-window-includes-threshold", "screen.py",
     "prox_lo <= a < prox_hi", "prox_lo <= a <= prox_hi",
     "TestExactBoundaries.test_amount_exactly_at_threshold_is_outside_proximity_window"),
    ("proximity-min-control-off-by-one", "screen.py",
     "if ctrl_count < min_control:", "if ctrl_count <= min_control:",
     "TestExactBoundaries.test_control_window_with_exactly_min_control_points_is_evaluated"),
    ("min-records-off-by-one", "screen.py",
     "if len(rows) < MIN_RECORDS:", "if len(rows) <= MIN_RECORDS:",
     "TestRefuseInsufficientLedgers.test_exactly_minimum_is_screened"),
    ("first-two-digits-screen-disabled", "screen.py",
     "        benford_first_two_digit_screen(amounts),\n", "",
     "TestRunScreens.test_tampered_ledger_overall_non_conforming_names_screens"),
    ("chi-square-comparison-flipped", "benford.py",
     "chi2_flag = chi2 > CHI_SQUARE_CRITICAL[test_name]", "chi2_flag = chi2 < CHI_SQUARE_CRITICAL[test_name]",
     "TestRunTest.test_run_first_digit_test_flags_chi_square_nonconformity_even_with_low_mad"),
    ("gate-salami-check-inverted", "gate.py",
     'if result["overall_verdict"] != "CONFORMING":\n        raise UnexpectedVerdictError(\n            f"salami',
     'if result["overall_verdict"] == "CONFORMING":\n        raise UnexpectedVerdictError(\n            f"salami',
     "TestCheckSalami.test_conforming_passes"),
]


def _run_suite(workdir):
    """Run the full suite in workdir. Returns (returncode, n_ran, failed ids)."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=workdir, capture_output=True, text=True, env=env,
    )
    ran = re.search(r"^Ran (\d+) tests?", p.stderr, re.M)
    failed = set()
    for name, ident in re.findall(r"^(test_\w+) \((.+?)\) \.\.\. (?:FAIL|ERROR)", p.stderr, re.M):
        failed.add(ident if ident.endswith(name) else ident + "." + name)
    return p.returncode, int(ran.group(1)) if ran else 0, failed


def run_code_mutants():
    """Returns (killed, total). Each survivor or wrong-killer is printed."""
    killed = 0
    with tempfile.TemporaryDirectory() as d:
        base = os.path.join(d, "base")
        shutil.copytree(ROOT, base, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        rc, n, failed = _run_suite(base)
        if rc != 0 or n == 0:
            print(f"[mutation-check] FAIL: control suite on unmutated copy rc={rc} ran={n} failed={sorted(failed)}")
            return 0, len(MUTANTS)
        print(f"[mutation-check] control: unmutated copy passes {n}/{n} tests")
        for i, (name, fname, old, new, killer) in enumerate(MUTANTS):
            work = os.path.join(d, f"m{i}")
            shutil.copytree(base, work)
            path = os.path.join(work, fname)
            with open(path) as f:
                src = f.read()
            if src.count(old) != 1:
                print(f"[mutation-check] FAIL: mutant {name}: target text found {src.count(old)} times in {fname}, need exactly 1")
                continue
            with open(path, "w") as f:
                f.write(src.replace(old, new))
            rc, n, failed = _run_suite(work)
            hit = any(x.endswith("." + killer) for x in failed)
            if rc != 0 and hit:
                killed += 1
                print(f"[mutation-check] mutant {name}: KILLED by {killer}")
            elif rc == 0:
                print(f"[mutation-check] mutant {name}: SURVIVED (suite stayed green)")
            else:
                print(f"[mutation-check] mutant {name}: killed, but NOT by {killer}; failing: {sorted(failed)[:3]}")
    return killed, len(MUTANTS)


def main():
    narrow_rows = synthesize.generate_tampered()
    wide_rows = synthesize.generate_tampered(low=synthesize.WIDE_TAMPER_LOW, high=synthesize.WIDE_TAMPER_HIGH)

    ok_narrow = _run_mutation_case(
        "narrow-band",
        narrow_rows,
        ["first_two_digits", "duplicate_concentration", "threshold_proximity"],
    )
    ok_wide = _run_mutation_case(
        "wide-band (threshold_proximity only)",
        wide_rows,
        ["threshold_proximity"],
    )

    killed, total = run_code_mutants()

    if not (ok_narrow and ok_wide) or killed != total:
        print(f"[mutation-check] FAIL: in-memory proofs {int(ok_narrow) + int(ok_wide)}/2, code mutants killed {killed}/{total}")
        return 1
    print(f"[mutation-check] PASS: in-memory proofs 2/2, code mutants killed {killed}/{total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
