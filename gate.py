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

EXPECTED_TAMPERED_SCREENS = {"first_two_digits", "duplicate_concentration"}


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


def run(out_dir="receipts", fixtures_dir="fixtures"):
    fixtures_path = Path(fixtures_dir)
    fixtures_path.mkdir(parents=True, exist_ok=True)
    clean_csv = fixtures_path / "clean.csv"
    tampered_csv = fixtures_path / "tampered.csv"

    synthesize.write_csv(synthesize.generate_clean(), clean_csv)
    synthesize.write_csv(synthesize.generate_tampered(), tampered_csv)

    clean_rows = synthesize.read_csv(clean_csv)
    tampered_rows = synthesize.read_csv(tampered_csv)

    clean_result = screen.run_screens(clean_rows)
    tampered_result = screen.run_screens(tampered_rows)

    check_clean(clean_result)
    check_tampered(tampered_result)

    receipt = {
        "clean": clean_result,
        "tampered": tampered_result,
        "expected_tampered_screens": sorted(EXPECTED_TAMPERED_SCREENS),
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
        f"TAMPERED: {tampered_result['n_records']} records, tamper_fraction={tamper_pct:.1f}%, "
        f"overall_verdict={tampered_result['overall_verdict']}, flagged={tampered_result['flagged_screens']}",
        "",
        f"first_digit chi2 (clean/tampered): "
        f"{clean_result['screens'][0]['chi_square']:.2f} / {tampered_result['screens'][0]['chi_square']:.2f} "
        f"(critical 15.51)",
        f"first_two_digits chi2 (clean/tampered): "
        f"{clean_result['screens'][1]['chi_square']:.2f} / {tampered_result['screens'][1]['chi_square']:.2f} "
        f"(critical 112.02)",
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
        f"tampered={receipt['tampered']['overall_verdict']} "
        f"flagged={receipt['tampered']['flagged_screens']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
