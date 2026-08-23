"""gate.py: runs the anomaly screens over the clean and tampered synthetic
fixtures and asserts they land on the expected verdicts (typed errors,
fail-closed) -- the demo's teeth. Mirrors ds-decision-lab's gate.py/receipts
conventions (typed exceptions, json.dump(..., sort_keys=True)).

Exit 0 + writes receipts/benford-run.json on success.
Exit 1, no receipts written, on any UnexpectedVerdictError (fail-closed).

Receipts carry no wall-clock timestamp by design: the fixtures are seeded and
deterministic, so the receipt is required to be byte-identical across
regenerations (see RUNBOOK.md / README.md 60-second run).
"""
import json
import sys
from pathlib import Path

import screen
import synthesize

EXPECTED_TAMPERED_SCREENS = {"first_two_digits", "duplicate_concentration", "threshold_proximity"}
# The widened-band ([4700,5000)) evasion fixture: closed ONLY by
# threshold_proximity -- the three original screens still report CONFORMING
# on it (see docs/adr/0001-benford-screens.md addendum), so requiring exactly
# this set proves the closure is specifically the new screen, not a
# side-effect of re-tuning an existing one.
EXPECTED_WIDE_TAMPERED_SCREENS = {"threshold_proximity"}


class UnexpectedVerdictError(Exception):
    """Raised when a fixture does not land on its expected screening verdict
    -- refusing (fail-closed) to write a receipt built on a demo that isn't
    proving what it claims to prove."""


def check_clean(result):
    if result["overall_verdict"] != "CONFORMING":
        raise UnexpectedVerdictError(
            f"clean fixture overall_verdict={result['overall_verdict']!r}, "
            f"expected CONFORMING; flagged_screens={result['flagged_screens']} "
            "-- refusing (fail-closed): the clean fixture must never trip a "
            "screen."
        )


def check_tampered(result):
    flagged = set(result["flagged_screens"])
    if result["overall_verdict"] != "NON-CONFORMING-INVESTIGATE":
        raise UnexpectedVerdictError(
            f"tampered fixture overall_verdict={result['overall_verdict']!r}, "
            "expected NON-CONFORMING-INVESTIGATE -- refusing (fail-closed): "
            "the planted threshold-splitting pattern must be caught."
        )
    if not EXPECTED_TAMPERED_SCREENS.issubset(flagged):
        raise UnexpectedVerdictError(
            f"tampered fixture flagged_screens={sorted(flagged)}, expected "
            f"at least {sorted(EXPECTED_TAMPERED_SCREENS)} -- refusing "
            "(fail-closed): the planted pattern's screens must be named."
        )
    if "first_digit" in flagged:
        raise UnexpectedVerdictError(
            "tampered fixture flagged 'first_digit' -- the planted pattern "
            "is designed to evade the coarse first-digit test (see "
            "docs/adr/0001-benford-screens.md); a first_digit flag here "
            "means the fixture's tuning has drifted from its documented "
            "design and needs re-tuning, not silent acceptance."
        )


def check_tampered_wide(result):
    """The red-team-confirmed widened-band ([4700,5000)) evasion fixture --
    same fraction, same seed as the shipped tampered fixture, just a $300-wide
    invented-amount band instead of $50-wide. Before threshold_proximity
    existed, this fixture evaded all four screens (see the ADR addendum);
    this check proves it stays caught, and specifically by the new screen."""
    flagged = set(result["flagged_screens"])
    if result["overall_verdict"] != "NON-CONFORMING-INVESTIGATE":
        raise UnexpectedVerdictError(
            f"wide-band tampered fixture overall_verdict={result['overall_verdict']!r}, "
            "expected NON-CONFORMING-INVESTIGATE -- refusing (fail-closed): "
            "the widened-band evasion must be caught by threshold_proximity."
        )
    if flagged != EXPECTED_WIDE_TAMPERED_SCREENS:
        raise UnexpectedVerdictError(
            f"wide-band tampered fixture flagged_screens={sorted(flagged)}, expected "
            f"exactly {sorted(EXPECTED_WIDE_TAMPERED_SCREENS)} -- refusing (fail-closed): "
            "the closure must be specifically threshold_proximity, not a side-effect "
            "of some other screen re-tuning."
        )


def check_salami(result):
    """The red-team-confirmed proportional salami-slicing fixture. This check
    asserts the HONEST boundary, not a fix: every screen in this module still
    reports CONFORMING on it. If this ever raises, either a screen changed
    enough to accidentally catch it (re-verify it isn't a false-positive-prone
    change) or the fixture itself drifted -- either way, this is a fail-closed
    guard on a documented claim (see docs/adr/0001-benford-screens.md 'known
    coverage boundary'), not a bug to silently patch over."""
    if result["overall_verdict"] != "CONFORMING":
        raise UnexpectedVerdictError(
            f"salami-slicing fixture overall_verdict={result['overall_verdict']!r}, "
            "expected CONFORMING -- the documented known-limitation claim no longer "
            "matches the code; update docs/adr/0001-benford-screens.md and README.md "
            "before changing this expectation, not after."
        )


def run(out_dir="receipts", fixtures_dir="fixtures"):
    fixtures_path = Path(fixtures_dir)
    fixtures_path.mkdir(parents=True, exist_ok=True)
    clean_csv = fixtures_path / "clean.csv"
    tampered_csv = fixtures_path / "tampered.csv"
    tampered_wide_csv = fixtures_path / "tampered-wide.csv"
    tampered_salami_csv = fixtures_path / "tampered-salami.csv"

    synthesize.write_csv(synthesize.generate_clean(), clean_csv)
    synthesize.write_csv(synthesize.generate_tampered(), tampered_csv)
    synthesize.write_csv(
        synthesize.generate_tampered(low=synthesize.WIDE_TAMPER_LOW, high=synthesize.WIDE_TAMPER_HIGH),
        tampered_wide_csv,
    )
    synthesize.write_csv(synthesize.generate_salami(), tampered_salami_csv)

    clean_rows = synthesize.read_csv(clean_csv)
    tampered_rows = synthesize.read_csv(tampered_csv)
    tampered_wide_rows = synthesize.read_csv(tampered_wide_csv)
    tampered_salami_rows = synthesize.read_csv(tampered_salami_csv)

    clean_result = screen.run_screens(clean_rows)
    tampered_result = screen.run_screens(tampered_rows)
    tampered_wide_result = screen.run_screens(tampered_wide_rows)
    tampered_salami_result = screen.run_screens(tampered_salami_rows)

    check_clean(clean_result)
    check_tampered(tampered_result)
    check_tampered_wide(tampered_wide_result)
    check_salami(tampered_salami_result)

    receipt = {
        "clean": clean_result,
        "tampered": tampered_result,
        "tampered_wide": tampered_wide_result,
        "tampered_salami": tampered_salami_result,
        "expected_tampered_screens": sorted(EXPECTED_TAMPERED_SCREENS),
        "expected_wide_tampered_screens": sorted(EXPECTED_WIDE_TAMPERED_SCREENS),
        "salami_known_limitation": (
            "proportional salami-slicing evades every screen in this module -- "
            "see docs/adr/0001-benford-screens.md 'known coverage boundary'"
        ),
    }

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    with open(out_path / "benford-run.json", "w") as f:
        json.dump(receipt, f, indent=2, sort_keys=True)
        f.write("\n")

    tamper_pct = synthesize.TAMPER_FRACTION * 100
    report_lines = [
        "# fraud-integrity-lab run report",
        "",
        f"CLEAN: {clean_result['n_records']} records, "
        f"overall_verdict={clean_result['overall_verdict']}, flagged={clean_result['flagged_screens']}",
        "",
        f"TAMPERED (narrow band, $50-wide): {tampered_result['n_records']} records, "
        f"tamper_fraction={tamper_pct:.1f}%, overall_verdict={tampered_result['overall_verdict']}, "
        f"flagged={tampered_result['flagged_screens']}",
        "",
        f"TAMPERED-WIDE (widened band, $300-wide, same fraction/seed -- red-team-confirmed "
        f"evasion of the original four screens): {tampered_wide_result['n_records']} records, "
        f"overall_verdict={tampered_wide_result['overall_verdict']}, "
        f"flagged={tampered_wide_result['flagged_screens']}",
        "",
        f"TAMPERED-SALAMI (proportional skim on every row -- red-team-confirmed, "
        f"documented KNOWN LIMITATION, not fixed): {tampered_salami_result['n_records']} records, "
        f"overall_verdict={tampered_salami_result['overall_verdict']}, "
        f"flagged={tampered_salami_result['flagged_screens']}",
        "",
        f"first_digit chi2 (clean/tampered): "
        f"{clean_result['screens'][0]['chi_square']:.2f} / {tampered_result['screens'][0]['chi_square']:.2f} "
        f"(critical 15.51)",
        f"first_two_digits chi2 (clean/tampered/tampered-wide): "
        f"{clean_result['screens'][1]['chi_square']:.2f} / {tampered_result['screens'][1]['chi_square']:.2f} / "
        f"{tampered_wide_result['screens'][1]['chi_square']:.2f} (critical 112.02)",
    ]
    with open(out_path / "run-report.md", "w") as f:
        f.write("\n".join(report_lines) + "\n")

    return receipt


def main():
    try:
        receipt = run()
    except UnexpectedVerdictError as e:
        print(f"[gate] REFUSED: {e}", file=sys.stderr)
        return 1

    print(
        f"[gate] OK: clean={receipt['clean']['overall_verdict']} "
        f"tampered={receipt['tampered']['overall_verdict']} flagged={receipt['tampered']['flagged_screens']} "
        f"tampered_wide={receipt['tampered_wide']['overall_verdict']} "
        f"flagged={receipt['tampered_wide']['flagged_screens']} "
        f"tampered_salami={receipt['tampered_salami']['overall_verdict']} (known limitation)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
