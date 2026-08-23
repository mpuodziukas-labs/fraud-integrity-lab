"""Anomaly screening over a ledger of amounts: Benford (first-digit,
first-two-digit) plus two complementary screens (duplicate-amount
concentration, round-number excess).

Screening discipline (AU-C 240 / fraud-triangle framing): every screen below
produces a lead, never an accusation. The only two verdict words this module
ever emits are CONFORMING and NON-CONFORMING-INVESTIGATE — an anomaly is a
reason to look closer, not a finding of wrongdoing. See README.md.
"""
from collections import Counter

import benford

# Empirically tuned against synthesize.py's clean/tampered fixtures (see that
# module's comment) — clean max single-amount share sits at 0.08%, the planted
# threshold-splitting pattern sits at 0.34%; the threshold below is centered
# between them with margin on both sides.
DUPLICATE_CONCENTRATION_THRESHOLD = 0.0015  # 0.15% of records sharing one amount

# Fraction of amounts that are exact multiples of $100. Clean data sits at 0%;
# set well above realistic organic round-number noise.
ROUND_NUMBER_THRESHOLD = 0.005  # 0.5%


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


def run_screens(rows):
    """rows: list of {"id":..., "amount":..., "label":...} (as produced by
    synthesize.py or read from a ledger csv). Returns per-screen results plus
    an overall CONFORMING / NON-CONFORMING-INVESTIGATE verdict."""
    amounts = [r["amount"] for r in rows]
    screens = [
        benford_first_digit_screen(amounts),
        benford_first_two_digit_screen(amounts),
        duplicate_concentration_screen(amounts),
        round_number_excess_screen(amounts),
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
    result = run_screens(rows)
    print(json.dumps(result, indent=2, sort_keys=True))
