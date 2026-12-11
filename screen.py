"""Anomaly screening over a ledger of amounts: Benford (first-digit,
first-two-digit) plus two complementary screens (duplicate-amount
concentration, round-number excess).

Screening discipline (AU-C 240 / fraud-triangle framing): every screen below
produces a lead, never an accusation. The only two verdict words this module
ever emits are CONFORMING and NON-CONFORMING-INVESTIGATE — an anomaly is a
reason to look closer, not a finding of wrongdoing. See README.md.
"""
import math
import sys
from collections import Counter

import benford

# Minimum ledger size: the smallest n at which every first-two-digit cell has
# an expected count of at least 5 (the usual chi-square validity rule of thumb,
# cited as convention). Below it the Benford statistics are not meaningful, so
# run_screens refuses instead of returning a verdict.
MIN_RECORDS = math.ceil(5 / min(benford.expected_first_two_digits().values()))


class InsufficientDataError(ValueError):
    """Ledger too small to screen. Raised instead of returning a verdict."""

# Empirically tuned against synthesize.py's clean/tampered fixtures (see that
# module's comment) — clean max single-amount share sits at 0.08%, the planted
# threshold-splitting pattern sits at 0.34%; the threshold below is centered
# between them with margin on both sides.
DUPLICATE_CONCENTRATION_THRESHOLD = 0.0015  # 0.15% of records sharing one amount

# Fraction of amounts that are exact multiples of $100. Clean data sits at 0%;
# set well above realistic organic round-number noise.
ROUND_NUMBER_THRESHOLD = 0.005  # 0.5%

# threshold_proximity: for each declared approval threshold T, compares the
# count of amounts in the "proximity" window (T - band, T) against an equal-
# width "control" window immediately below it (T - 2*band, T - band). A
# smooth, scale-invariant process (this lab's clean lognormal ledger) shows
# comparable density in the two adjacent windows; a threshold-splitting
# pattern concentrates invented amounts just under the cap, which spikes the
# proximity window regardless of how WIDE the invented-amount range is --
# unlike the Benford screens, this signal doesn't depend on which first-two-
# digit cell the invented amounts land in. Independent of Benford.
#
# Empirically tuned against the shipped fixtures (see synthesize.py and
# docs/adr/0001-benford-screens.md addendum): with band_fraction=0.06, the
# clean fixture's proximity/control ratio sits at 0.74-1.21 across all three
# thresholds; the shipped $50-wide tampered fixture ([4950,5000)) hits 2.29 at
# T=5000; a widened $300-wide tampered fixture ([4700,5000), same fraction,
# same seed) hits 2.56 at T=5000 -- both clear ratio_threshold=1.5 with
# margin, at IDENTICAL tamper volume, which is exactly the invariant this
# screen exists to catch.
THRESHOLD_PROXIMITY_THRESHOLDS = (1000.0, 5000.0, 10000.0)
THRESHOLD_PROXIMITY_BAND_FRACTION = 0.06
THRESHOLD_PROXIMITY_RATIO = 1.5
# Skip a threshold if its control window has too few points to compare against
# -- avoids flagging on small-sample noise at sparsely-populated thresholds.
THRESHOLD_PROXIMITY_MIN_CONTROL = 5


def benford_first_digit_screen(amounts):
    r = benford.run_first_digit_test(amounts)
    return {"screen": "first_digit", **r}


def benford_first_two_digit_screen(amounts):
    r = benford.run_first_two_digit_test(amounts)
    return {"screen": "first_two_digits", **r}


def duplicate_concentration_screen(amounts, threshold=DUPLICATE_CONCENTRATION_THRESHOLD):
    n = len(amounts)
    counts = Counter(amounts)
    amount, max_count = counts.most_common(1)[0] if counts else (None, 0)
    fraction = max_count / n if n else 0.0
    verdict = "NON-CONFORMING-INVESTIGATE" if fraction > threshold else "CONFORMING"
    return {
        "screen": "duplicate_concentration",
        "n": n,
        "most_common_amount": amount,
        "most_common_count": max_count,
        "most_common_fraction": fraction,
        "threshold": threshold,
        "verdict": verdict,
    }


def round_number_excess_screen(amounts, threshold=ROUND_NUMBER_THRESHOLD):
    n = len(amounts)
    round_count = sum(1 for a in amounts if a % 100 == 0)
    fraction = round_count / n if n else 0.0
    verdict = "NON-CONFORMING-INVESTIGATE" if fraction > threshold else "CONFORMING"
    return {
        "screen": "round_number_excess",
        "n": n,
        "round_count": round_count,
        "round_fraction": fraction,
        "threshold": threshold,
        "verdict": verdict,
    }


def threshold_proximity_screen(
    amounts,
    thresholds=THRESHOLD_PROXIMITY_THRESHOLDS,
    band_fraction=THRESHOLD_PROXIMITY_BAND_FRACTION,
    ratio_threshold=THRESHOLD_PROXIMITY_RATIO,
    min_control=THRESHOLD_PROXIMITY_MIN_CONTROL,
):
    per_threshold = []
    flagged_any = False
    for t in thresholds:
        band = t * band_fraction
        prox_lo, prox_hi = t - band, t
        ctrl_lo, ctrl_hi = t - 2 * band, t - band
        prox_count = sum(1 for a in amounts if prox_lo <= a < prox_hi)
        ctrl_count = sum(1 for a in amounts if ctrl_lo <= a < ctrl_hi)
        if ctrl_count < min_control:
            per_threshold.append({
                "threshold": t,
                "band": band,
                "proximity_count": prox_count,
                "control_count": ctrl_count,
                "ratio": None,
                "flagged": False,
                "note": "insufficient control-window data",
            })
            continue
        ratio = prox_count / ctrl_count
        flagged = ratio > ratio_threshold
        flagged_any = flagged_any or flagged
        per_threshold.append({
            "threshold": t,
            "band": band,
            "proximity_count": prox_count,
            "control_count": ctrl_count,
            "ratio": ratio,
            "flagged": flagged,
        })
    verdict = "NON-CONFORMING-INVESTIGATE" if flagged_any else "CONFORMING"
    return {"screen": "threshold_proximity", "thresholds": per_threshold, "verdict": verdict}


def run_screens(rows):
    """rows: list of {"id":..., "amount":..., "label":...} (as produced by
    synthesize.py or read from a ledger csv). Returns per-screen results plus
    an overall CONFORMING / NON-CONFORMING-INVESTIGATE verdict."""
    if len(rows) < MIN_RECORDS:
        raise InsufficientDataError(
            f"ledger has {len(rows)} rows, need at least {MIN_RECORDS} to screen"
        )
    amounts = [r["amount"] for r in rows]
    screens = [
        benford_first_digit_screen(amounts),
        benford_first_two_digit_screen(amounts),
        duplicate_concentration_screen(amounts),
        round_number_excess_screen(amounts),
        threshold_proximity_screen(amounts),
    ]
    flagged = [s["screen"] for s in screens if s["verdict"] == "NON-CONFORMING-INVESTIGATE"]
    overall = "NON-CONFORMING-INVESTIGATE" if flagged else "CONFORMING"
    return {
        "n_records": len(rows),
        "screens": screens,
        "flagged_screens": flagged,
        "overall_verdict": overall,
    }


if __name__ == "__main__":
    import argparse
    import json

    import synthesize

    parser = argparse.ArgumentParser(description="Run anomaly screens over a ledger csv.")
    parser.add_argument("csv_path")
    args = parser.parse_args()
    rows = synthesize.read_csv(args.csv_path)
    try:
        result = run_screens(rows)
    except InsufficientDataError as e:
        print(f"[screen] REFUSED: {e}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(result, indent=2, sort_keys=True))
