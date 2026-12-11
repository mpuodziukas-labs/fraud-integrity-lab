"""gate.py: runs the anomaly screens over the clean and tampered synthetic
fixtures and asserts they land on the expected verdicts (typed errors,
fail-closed) -- the demo's teeth. Mirrors ds-decision-lab's gate.py/receipts
conventions (typed exceptions, json.dump(..., sort_keys=True)).

Exit 0 + writes receipts/benford-run.json and receipts/RESULTS.md on success.
Exit 1, no receipts written, on any UnexpectedVerdictError (fail-closed).

Receipts carry no wall-clock timestamp by design: the fixtures are seeded and
deterministic, so the receipt is required to be byte-identical across
regenerations (see RUNBOOK.md / README.md 60-second run).
"""
import json
import sys
from pathlib import Path

import benford
import screen
import synthesize

LEDGERS = ("clean", "tampered", "tampered_wide", "tampered_salami")
PLANTED_LEDGERS = LEDGERS[1:]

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


def _screen(result, name):
    return next(x for x in result["screens"] if x["screen"] == name)


def _proximity_ratio(result, threshold=5000.0):
    t = next(x for x in _screen(result, "threshold_proximity")["thresholds"] if x["threshold"] == threshold)
    return t["ratio"]


LAST_CENT_CRITICAL_DF9 = 16.919  # chi-square, df=9, alpha=0.05 (convention, as in benford.py)


def last_cent_chi2(rows):
    """Chi-square of the last cent digit against a uniform 0-9 split. A rejected
    candidate screen (see the ADR): reported here so the rejection is reproducible,
    never used to flag a ledger."""
    counts = [0] * 10
    for r in rows:
        counts[round(r["amount"] * 100) % 10] += 1
    expected = len(rows) / 10
    return sum((o - expected) ** 2 / expected for o in counts)


def render_results(receipt):
    """Every figure the README quotes, one per line, derived only from the
    receipt (no clock, no environment) so two runs print identical text."""
    n_screens = len(receipt["clean"]["screens"])
    lines = ["# fraud-integrity-lab results (all data synthetic)", ""]
    for name in LEDGERS:
        r = receipt[name]
        lines.append(
            f"ledger {name}: rows={r['n_records']} "
            f"planted={receipt['planted_rows'][name]}/{r['n_records']} "
            f"flagged={len(r['flagged_screens'])}/{n_screens} overall={r['overall_verdict']}"
        )
    lines.append("")
    for s in receipt["clean"]["screens"]:
        name = s["screen"]
        cell = {
            led: "FLAG" if name in receipt[led]["flagged_screens"] else "pass" for led in LEDGERS
        }
        caught = sum(1 for led in PLANTED_LEDGERS if cell[led] == "FLAG")
        planted = " ".join(f"{led}={cell[led]}" for led in PLANTED_LEDGERS)
        lines.append(
            f"screen {name}: caught {caught}/{len(PLANTED_LEDGERS)} planted ledgers ({planted}) clean={cell['clean']}"
        )
    lines.append("")
    lines.append(f"planted band tampered: [{synthesize.TAMPER_LOW}, {synthesize.TAMPER_HIGH})")
    lines.append(f"planted band tampered_wide: [{synthesize.WIDE_TAMPER_LOW}, {synthesize.WIDE_TAMPER_HIGH})")
    lines.append(f"salami skim rate per row: [{synthesize.SALAMI_LOW_RATE}, {synthesize.SALAMI_HIGH_RATE})")
    lines.append(f"minimum ledger rows to screen: {screen.MIN_RECORDS}")
    lines.append(
        f"first_two_digits expected share of cell 49: {benford.expected_first_two_digits()['49'] * 100:.2f}%"
    )
    lines.append("")
    c = receipt
    crit1 = benford.CHI_SQUARE_CRITICAL["first_digit"]
    crit2 = benford.CHI_SQUARE_CRITICAL["first_two_digits"]
    fd = [_screen(c[led], "first_digit")["chi_square"] for led in ("clean", "tampered")]
    ftd = [_screen(c[led], "first_two_digits")["chi_square"] for led in ("clean", "tampered", "tampered_wide")]
    lines.append(f"first_digit chi2 clean/tampered: {fd[0]:.2f} / {fd[1]:.2f} (critical {crit1:.2f})")
    lines.append(
        f"first_two_digits chi2 clean/tampered/tampered_wide: "
        f"{ftd[0]:.2f} / {ftd[1]:.2f} / {ftd[2]:.2f} (critical {crit2:.2f})"
    )
    ratios = " / ".join(f"{_proximity_ratio(c[led]):.2f}" for led in LEDGERS)
    lines.append(
        f"threshold_proximity ratio at 5000 clean/tampered/tampered_wide/tampered_salami: "
        f"{ratios} (limit {screen.THRESHOLD_PROXIMITY_RATIO})"
    )
    lc = receipt["last_cent_chi2"]
    lines.append(
        f"last_cent_digit chi2 clean/tampered_salami: {lc['clean']:.2f} / {lc['tampered_salami']:.2f} "
        f"(critical {LAST_CENT_CRITICAL_DF9:.2f}, df 9, not a shipped screen)"
    )
    return "\n".join(lines)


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

    planted = {
        name: sum(1 for r in rows if r["label"] == "SYNTHETIC-TAMPERED")
        for name, rows in zip(LEDGERS, (clean_rows, tampered_rows, tampered_wide_rows, tampered_salami_rows))
    }
    receipt = {
        "planted_rows": planted,
        "clean": clean_result,
        "tampered": tampered_result,
        "tampered_wide": tampered_wide_result,
        "tampered_salami": tampered_salami_result,
        "last_cent_chi2": {
            "clean": last_cent_chi2(clean_rows),
            "tampered_salami": last_cent_chi2(tampered_salami_rows),
        },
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

    with open(out_path / "RESULTS.md", "w") as f:
        f.write(render_results(receipt) + "\n")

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
    print(render_results(receipt))
    return 0


if __name__ == "__main__":
    sys.exit(main())
