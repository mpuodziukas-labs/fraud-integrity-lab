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

Both proofs restore the real screens afterward and confirm detection returns.
Non-vacuous proof the tampered fixtures are load-bearing on the named
screens -- mirrors ds-decision-lab's engine/mutation_check.py pattern.
"""
import sys

import screen
import synthesize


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

    if not (ok_narrow and ok_wide):
        return 1
    print("[mutation-check] PASS: both fixtures' detection proven non-vacuous, screens restored")
    return 0


if __name__ == "__main__":
    sys.exit(main())
