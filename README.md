# fraud-integrity-lab — Benford's Law + anomaly screening

## Run

`python3 gate.py` — 60 seconds or less (typically well under 1 second).

Generates two seeded synthetic ledgers (clean, tampered), runs four
screens over each, asserts they land on the expected verdict, and writes
`receipts/benford-run.json` + `receipts/run-report.md`. Exit 0 on success.

```
python3 -m unittest discover -s tests    # 40 tests, all green
python3 mutation_check.py                # proves the tampered fixture is load-bearing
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

| Screen | What it checks | Catches the planted pattern? |
|---|---|---|
| `first_digit` | Benford first-digit conformity (MAD + chi-square) | No — by design, see ADR |
| `first_two_digits` | Benford first-two-digit conformity (MAD + chi-square) | Yes |
| `duplicate_concentration` | Is one amount value over-represented? | Yes |
| `round_number_excess` | Are amounts suspiciously round ($100 multiples)? | Not this pattern (complementary) |

## The planted pattern

`synthesize.generate_tampered()` takes the same base ledger as
`generate_clean()` and overwrites 1.2% of rows with invented amounts
uniform in `[4950, 5000)` — a classic threshold-splitting pattern: amounts
kept just under a $5,000 approval threshold. `gate.py` proves this planted
pattern is caught by `first_two_digits` and `duplicate_concentration`,
and — by design — evades the coarser `first_digit` test. See
`docs/adr/0001-benford-screens.md` for why.

## Files

- `benford.py` — expected Benford distributions, digit extraction, MAD,
  chi-square, Nigrini conformity bands (stdlib only).
- `synthesize.py` — seeded, deterministic clean/tampered ledger generators.
- `screen.py` — the four screens + overall verdict.
- `gate.py` — runs both fixtures, asserts expected verdicts (typed errors,
  fail-closed), writes `receipts/benford-run.json`.
- `mutation_check.py` — proves the tampered fixture's detection is
  load-bearing, not a coincidence.
- `tests/` — 40 unit tests (red-first).
- `RUNBOOK.md` — failure modes.
- `docs/adr/0001-benford-screens.md` — why MAD + chi-square, why the
  planted pattern evades first-digit but not first-two-digit/duplicate.
