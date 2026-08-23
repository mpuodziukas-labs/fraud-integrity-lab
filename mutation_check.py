"""Mutation-proof check for screen.py: monkeypatches the two screens that
catch the tampered fixture (first_two_digits, duplicate_concentration) to
no-op IN-MEMORY (never touches screen.py on disk), reruns the tampered
fixture, and proves the gate would have silently passed the planted
threshold-splitting pattern if those screens were disabled. Then restores
the real screens and proves the pattern is caught again. Non-vacuous proof
the tampered fixture is load-bearing on those specific screens -- mirrors
ds-decision-lab's engine/mutation_check.py pattern.
"""
import sys

import screen
import synthesize


def main():
    tampered_rows = synthesize.generate_tampered()

    original_first_two = screen.benford_first_two_digit_screen
    original_dup = screen.duplicate_concentration_screen

    # --- 1. baseline: screens ON, must catch the planted pattern ---
    baseline = screen.run_screens(tampered_rows)
    if baseline["overall_verdict"] != "NON-CONFORMING-INVESTIGATE":
        print("[mutation-check] FAIL: baseline did not catch tampered fixture")
        return 1
    print("[mutation-check] baseline (screens ON): tampered fixture correctly "
          f"flagged NON-CONFORMING-INVESTIGATE via {baseline['flagged_screens']}")

    # --- 2. mutate: bypass the two flagging screens in-process ---
    def _noop_first_two(amounts):
        return {"screen": "first_two_digits", "verdict": "CONFORMING", "_mutated": True}

    def _noop_dup(amounts):
        return {"screen": "duplicate_concentration", "verdict": "CONFORMING", "_mutated": True}

    screen.benford_first_two_digit_screen = _noop_first_two
    screen.duplicate_concentration_screen = _noop_dup
    try:
        mutated = screen.run_screens(tampered_rows)
        if mutated["overall_verdict"] == "CONFORMING":
            print("[mutation-check] MUTATED (first_two_digits + duplicate_concentration "
                  "disabled): tampered fixture silently PASSED as CONFORMING. This is "
                  "the RED state: proves those screens are load-bearing, not vacuous.")
            mutation_had_teeth = True
        else:
            print("[mutation-check] MUTATED but still flagged "
                  f"{mutated['flagged_screens']} -- screens are NOT the thing catching "
                  "the tampered fixture (vacuous test). FAIL.")
            mutation_had_teeth = False
    finally:
        # --- 3. restore ---
        screen.benford_first_two_digit_screen = original_first_two
        screen.duplicate_concentration_screen = original_dup

    # --- 4. confirm restore: screens ON again, must catch it ---
    restored = screen.run_screens(tampered_rows)
    if restored["overall_verdict"] != "NON-CONFORMING-INVESTIGATE":
        print("[mutation-check] FAIL: did not catch tampered fixture after restore")
        return 1
    print("[mutation-check] restored (screens ON): tampered fixture correctly "
          f"flagged NON-CONFORMING-INVESTIGATE again via {restored['flagged_screens']}")

    if not mutation_had_teeth:
        return 1
    print("[mutation-check] PASS: mutation proven non-vacuous, screens restored")
    return 0


if __name__ == "__main__":
    sys.exit(main())
