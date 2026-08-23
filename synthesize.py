"""Seeded, deterministic synthetic ledger generators.

CLEAN: amounts drawn from a multiplicative (lognormal) process — this class of
process is naturally Benford-conforming because it is scale-invariant (see
docs/adr/0001-benford-screens.md).

TAMPERED: the same base population, with a fraction of rows overwritten by a
classic threshold-splitting fraud pattern — invented amounts drawn uniformly
from [4000, 5000), just under a $5,000 approval threshold, rounded to a coarse
$25 step (real invented-amount fraud tends to cluster on round-ish figures,
which also creates duplicate-amount concentration).

All rows are labeled SYNTHETIC-CLEAN or SYNTHETIC-TAMPERED — this is fabricated
demonstration data, never real financial records.
"""
import csv
import math
import random

SEED = 20260823
DEFAULT_N = 5000
# Tuned empirically (see screen.py's chi-square thresholds) so the planted pattern
# clears the first-two-digit chi-square critical value while staying under the
# first-digit one — demonstrating that threshold-splitting hides in the coarse
# first-digit test but surfaces in the finer first-two-digit + duplicate screens.
TAMPER_FRACTION = 0.012
TAMPER_LOW = 4950.0
TAMPER_HIGH = 5000.0
TAMPER_ROUND_STEP = 10

# Red-team-confirmed evasion (A): widening the invented-amount band to $300
# (same TAMPER_FRACTION, same seed) drops the first-two-digit chi-square from
# ~164 to ~100 -- under its 112.02 critical value -- so it, first_digit,
# duplicate_concentration, and round_number_excess all report CONFORMING.
# `screen.threshold_proximity_screen` closes this hole (see
# docs/adr/0001-benford-screens.md addendum); it does not depend on the band
# width, only on excess mass just under the threshold.
WIDE_TAMPER_LOW = 4700.0
WIDE_TAMPER_HIGH = 5000.0

# Red-team-confirmed evasion (B): proportional salami-slicing. Every row is
# skimmed by an independent random rate in [SALAMI_LOW_RATE, SALAMI_HIGH_RATE)
# -- a near-1 multiplicative perturbation. This is NOT closed by any screen in
# this module (see docs/adr/0001-benford-screens.md "known coverage
# boundary") -- `generate_salami` exists so that honest gap is receipted by a
# fixture and a test, not just asserted in prose.
SALAMI_LOW_RATE = 0.001
SALAMI_HIGH_RATE = 0.01


def _base_amounts(n, seed):
    rng = random.Random(seed)
    amounts = []
    for _ in range(n):
        # multiplicative/lognormal process: exp(gaussian) is scale-invariant,
        # which is the generative condition under which Benford's law arises.
        amount = round(math.exp(rng.gauss(6.0, 2.5)), 2)
        if amount <= 0:
            amount = 0.01
        amounts.append(amount)
    return amounts


def generate_clean(n=DEFAULT_N, seed=SEED):
    amounts = _base_amounts(n, seed)
    return [
        {"id": i, "amount": amounts[i], "label": "SYNTHETIC-CLEAN"}
        for i in range(n)
    ]


def generate_tampered(
    n=DEFAULT_N,
    seed=SEED,
    tamper_fraction=TAMPER_FRACTION,
    low=TAMPER_LOW,
    high=TAMPER_HIGH,
    round_step=TAMPER_ROUND_STEP,
    bypass=False,
):
    """bypass=True produces the base population with NO tampering applied — used
    by mutation_check.py to prove the tampered fixture's detection is load-bearing
    on the planted pattern, not an artifact of the base generator.

    low/high default to the shipped $50-wide band (TAMPER_LOW/TAMPER_HIGH);
    pass WIDE_TAMPER_LOW/WIDE_TAMPER_HIGH for the $300-wide evasion fixture —
    same generative shape, wider invented-amount range, at the same
    tamper_fraction and seed."""
    amounts = _base_amounts(n, seed)
    rows = [
        {"id": i, "amount": amounts[i], "label": "SYNTHETIC-CLEAN"}
        for i in range(n)
    ]
    if bypass:
        return rows

    # deterministic selection of which rows get tampered, from a seed derived
    # from the base seed (independent stream, still fully reproducible).
    select_rng = random.Random(seed + 1)
    n_tamper = int(n * tamper_fraction)
    tamper_indices = select_rng.sample(range(n), n_tamper)

    amount_rng = random.Random(seed + 2)
    for idx in tamper_indices:
        raw = amount_rng.uniform(low, high)
        stepped = round(raw / round_step) * round_step
        rows[idx]["amount"] = float(stepped)
        rows[idx]["label"] = "SYNTHETIC-TAMPERED"
    return rows


def generate_salami(n=DEFAULT_N, seed=SEED, low_rate=SALAMI_LOW_RATE, high_rate=SALAMI_HIGH_RATE):
    """Every row skimmed by an independent random proportional rate in
    [low_rate, high_rate) -- classic salami-slicing. Unlike generate_tampered,
    this touches EVERY row (not a subset) and never invents a round or
    threshold-adjacent amount, which is exactly why it evades every screen in
    this module (see docs/adr/0001-benford-screens.md)."""
    amounts = _base_amounts(n, seed)
    rate_rng = random.Random(seed + 3)
    rows = []
    for i in range(n):
        rate = rate_rng.uniform(low_rate, high_rate)
        skimmed = round(amounts[i] * (1 - rate), 2)
        rows.append({"id": i, "amount": skimmed, "label": "SYNTHETIC-TAMPERED"})
    return rows


def write_csv(rows, path):
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "amount", "label"])
        writer.writeheader()
        for r in rows:
            writer.writerow(r)


def read_csv(path):
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        return [
            {"id": int(r["id"]), "amount": float(r["amount"]), "label": r["label"]}
            for r in reader
        ]


if __name__ == "__main__":
    import argparse
    import os

    parser = argparse.ArgumentParser(description="Generate synthetic ledger fixtures.")
    parser.add_argument("--outdir", default="fixtures")
    args = parser.parse_args()
    os.makedirs(args.outdir, exist_ok=True)
    write_csv(generate_clean(), os.path.join(args.outdir, "clean.csv"))
    write_csv(generate_tampered(), os.path.join(args.outdir, "tampered.csv"))
    write_csv(generate_tampered(bypass=True), os.path.join(args.outdir, "tampered-bypassed.csv"))
    write_csv(
        generate_tampered(low=WIDE_TAMPER_LOW, high=WIDE_TAMPER_HIGH),
        os.path.join(args.outdir, "tampered-wide.csv"),
    )
    write_csv(generate_salami(), os.path.join(args.outdir, "tampered-salami.csv"))
    print(f"wrote fixtures to {args.outdir}/")
