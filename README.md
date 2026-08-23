# fraud-integrity-lab — Benford's Law + anomaly screening

## Run

`python3 gate.py` — 60 seconds or less (typically well under 1 second).

Generates two seeded synthetic ledgers (clean, tampered), runs four
screens over each, asserts they land on the expected verdict, and writes
`receipts/benford-run.json` + `receipts/run-report.md`. Exit 0 on success.

```
python3 -m unittest discover -s tests    # 58 tests, all green
python3 mutation_check.py                # proves the tampered fixtures are load-bearing
```

## What this is (and isn't)

This is a **screening** demo, not a fraud-detection product. Every screen
below produces one of exactly two verdicts: `CONFORMING` or
`NON-CONFORMING-INVESTIGATE`. The word "fraud" never appears as a
verdict, anywhere in this codebase — an anomaly is a lead for a human
reviewer to look at, not an accusation, a finding, or a conclusion. This
mirrors AU-C 240 (auditor's responsibility relating to fraud) discipline:
statistical screens raise questions; they do not answer them. See
`docs/adr/0001-benford-screens.md` for the theory and the fraud-triangle
framing.

**All data in this repo is synthetic.** `synthesize.py` generates two
seeded ledgers — every row is labeled `SYNTHETIC-CLEAN` or
`SYNTHETIC-TAMPERED`. There is no real financial data anywhere in this
repository.

## Screens

| Screen | What it checks | Catches the narrow ($50) planted pattern? | Catches the widened ($300) pattern? |
|---|---|---|---|
| `first_digit` | Benford first-digit conformity (MAD + chi-square) | No — by design, see ADR | No |
| `first_two_digits` | Benford first-two-digit conformity (MAD + chi-square) | Yes | No — this is the evasion hole |
| `duplicate_concentration` | Is one amount value over-represented? | Yes | No — this is the evasion hole |
| `round_number_excess` | Are amounts suspiciously round ($100 multiples)? | Not this pattern (complementary) | No |
| `threshold_proximity` | Excess mass in a band just below a declared approval threshold, vs a control band immediately below it | Yes | Yes — independent of Benford, this is what closes the hole |

## The planted pattern

`synthesize.generate_tampered()` takes the same base ledger as
`generate_clean()` and overwrites 1.2% of rows with invented amounts
uniform in `[4950, 5000)` by default — a classic threshold-splitting
pattern: amounts kept just under a $5,000 approval threshold. `gate.py`
proves this planted pattern is caught by `first_two_digits`,
`duplicate_concentration`, and `threshold_proximity`, and — by design —
evades the coarser `first_digit` test. See
`docs/adr/0001-benford-screens.md` for why.

**Red-team-confirmed evasion, closed:** widening the invented-amount band
to `[4700, 5000)` — same fraction, same seed, three times the width — used
to evade all four original screens (first-two-digit chi-square drops from
~164 to ~100, under the ~112 critical value; the wider spread of invented
amounts also dilutes duplicate-amount concentration below its threshold).
`threshold_proximity` closes this: it compares mass just under the
threshold to mass in an equal-width control band further below, which
doesn't care how wide the invented-amount range is — only that it's
concentrated near the cap. `gate.py` runs both the narrow and the widened
fixture and asserts the widened one is caught *specifically* by
`threshold_proximity` (`fixtures/tampered-wide.csv`).

## Known coverage boundary — what still evades every screen here

**Proportional salami-slicing evades all five screens.** If every row is
skimmed by an independent small rate (`synthesize.generate_salami`, 0.1%
to 1% off each amount), no screen here catches it:

- It isn't threshold-adjacent, so `threshold_proximity` doesn't fire.
- Multiplying by a near-1 random factor barely perturbs the leading
  digits, so both Benford tests stay conforming.
- No round or duplicate amounts get introduced, so
  `round_number_excess`/`duplicate_concentration` stay conforming.
- A last-cent-digit uniformity test was tried and rejected: it doesn't
  discriminate — clean-fixture cents are already close to uniform (this
  lab's clean generator rounds a continuous random amount to 2 decimals),
  so a proportional skim doesn't move that statistic in a detectable
  direction. Faking a discriminator here would just be a false-positive
  generator on real data; it's documented as a limitation instead.

`gate.py` runs `fixtures/tampered-salami.csv` and asserts it stays
`CONFORMING` — this is a receipted claim, not an oversight. **This is the
brand: screening is a lead, not proof.** A statistical screen that claims
to catch everything is lying; this one names exactly what it catches and
exactly what it doesn't. See `docs/adr/0001-benford-screens.md` for the
full reasoning.

## Files

- `benford.py` — expected Benford distributions, digit extraction, MAD,
  chi-square, Nigrini conformity bands (stdlib only).
- `synthesize.py` — seeded, deterministic clean/tampered/tampered-wide/
  tampered-salami ledger generators.
- `screen.py` — the five screens + overall verdict.
- `gate.py` — runs all four fixtures, asserts expected verdicts (typed
  errors, fail-closed), writes `receipts/benford-run.json`.
- `mutation_check.py` — proves the tampered fixtures' detection is
  load-bearing, not a coincidence (narrow-band via three screens, widened-
  band via `threshold_proximity` alone).
- `tests/` — 58 unit tests (red-first), including `tests/test_evasions.py`
  reproducing the two red-team-confirmed evasions.
- `RUNBOOK.md` — failure modes.
- `docs/adr/0001-benford-screens.md` — why MAD + chi-square, why the
  planted pattern evades first-digit but not first-two-digit/duplicate,
  the `threshold_proximity` addendum, and the known coverage boundary.
