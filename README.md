# fraud-integrity-lab: Benford's Law and anomaly screening

Five integrity screens on synthetic ledgers with planted threshold-evasion patterns. `threshold_proximity` flags 2/3 of the planted ledgers and the other four screens flag 0/3 or 1/3; the misses are listed under Limits. This repo is a lab, not a fraud-detection product. The name refers to the fraud-shaped patterns planted in the data. Nothing here detects fraud in a real ledger.

<!-- if-then:begin sha=4f7938db -->
Screens a ledger for threshold evasion and calls each hit a lead, never fraud.

| if | then | expect |
|---|---|---|
| you want to see the planted tampered ledger flagged by three of five screens | run `python3 screen.py fixtures/tampered.csv` | exit 0, last lines below |

```text
      ],
      "verdict": "NON-CONFORMING-INVESTIGATE"
    }
  ]
}
```

| caught | limit |
|---|---|
| overall_verdict NON-CONFORMING-INVESTIGATE; flagged first_two_digits; flagged duplicate_concentration; flagged threshold_proximity; n_records 5000 | Salami-slicing passes every screen: the planted tampered_salami ledger has 5000/5000 planted rows and flags 0/5. Data is synthetic. |

Exit 0 means these checks passed on this repo's own cases. It does not grade any other result.
<!-- if-then:end -->

**All data here is synthetic.** No real ledger, customer or transaction appears anywhere in this repository.

One command, from a fresh clone: `make all` (tests, mutation check, regenerate receipts). Needs only Python 3 and the standard library. Override the interpreter with `make all PYTHON=/path/to/python3`.

Every screen returns one of two verdicts, `CONFORMING` or `NON-CONFORMING-INVESTIGATE`. A flag is a lead for a human reviewer, not an accusation, and the word "fraud" is never emitted as a verdict. Scope and success criteria are in `SPEC.md`.

## Numbers you can rerun

Every figure below is a line printed by the command in its last column. `python3 gate.py` (also run by `make regen`) prints them and writes them to `receipts/RESULTS.md`. A test (`tests/test_gate.py`) fails if a value in this table stops matching the gate output. Planted rows are rows labeled `SYNTHETIC-TAMPERED`. The same test also fails if the unit-test count row stops matching the number of tests `make test` runs.

Spec: `SPEC.md`. Every requirement names its oracle command and is covered by a tagged test; `python3 tools/spec_trace.py --table` prints the map.

### What it catches and what it provably misses

Run `python3 gate.py`. These four printed lines are also rows in the table below.

- Catches the threshold-evasion patterns, in the screen that measures mass under the threshold: `screen threshold_proximity: caught 2/3 planted ledgers (tampered=FLAG tampered_wide=FLAG tampered_salami=pass) clean=pass`.
- Misses them, in the screens that read digit and roundness: `screen first_digit: caught 0/3 planted ledgers (tampered=pass tampered_wide=pass tampered_salami=pass) clean=pass` and `screen round_number_excess: caught 0/3 planted ledgers (tampered=pass tampered_wide=pass tampered_salami=pass) clean=pass`.
- Misses salami-slicing, in every screen: `ledger tampered_salami: rows=5000 planted=5000/5000 flagged=0/5 overall=CONFORMING`. All 5000 rows are planted and the ledger still passes.

| Figure | Value | Label | Command |
|---|---|---|---|
| Clean ledger | `ledger clean: rows=5000 planted=0/5000 flagged=0/5 overall=CONFORMING` | synthetic | `python3 gate.py` |
| Narrow planted pattern | `ledger tampered: rows=5000 planted=60/5000 flagged=3/5 overall=NON-CONFORMING-INVESTIGATE` | synthetic | `python3 gate.py` |
| Widened planted pattern | `ledger tampered_wide: rows=5000 planted=60/5000 flagged=1/5 overall=NON-CONFORMING-INVESTIGATE` | synthetic | `python3 gate.py` |
| Salami-slicing (known miss) | `ledger tampered_salami: rows=5000 planted=5000/5000 flagged=0/5 overall=CONFORMING` | synthetic | `python3 gate.py` |
| Narrow band of planted amounts | `planted band tampered: [4950.0, 5000.0)` | synthetic | `python3 gate.py` |
| Widened band of planted amounts | `planted band tampered_wide: [4700.0, 5000.0)` | synthetic | `python3 gate.py` |
| Salami skim rate on every row | `salami skim rate per row: [0.001, 0.01)` | synthetic | `python3 gate.py` |
| Smallest ledger a screen accepts | `minimum ledger rows to screen: 1146` | synthetic | `python3 gate.py` |
| `first_digit` coverage | `screen first_digit: caught 0/3 planted ledgers (tampered=pass tampered_wide=pass tampered_salami=pass) clean=pass` | synthetic | `python3 gate.py` |
| `first_two_digits` coverage | `screen first_two_digits: caught 1/3 planted ledgers (tampered=FLAG tampered_wide=pass tampered_salami=pass) clean=pass` | synthetic | `python3 gate.py` |
| `duplicate_concentration` coverage | `screen duplicate_concentration: caught 1/3 planted ledgers (tampered=FLAG tampered_wide=pass tampered_salami=pass) clean=pass` | synthetic | `python3 gate.py` |
| `round_number_excess` coverage | `screen round_number_excess: caught 0/3 planted ledgers (tampered=pass tampered_wide=pass tampered_salami=pass) clean=pass` | synthetic | `python3 gate.py` |
| `threshold_proximity` coverage | `screen threshold_proximity: caught 2/3 planted ledgers (tampered=FLAG tampered_wide=FLAG tampered_salami=pass) clean=pass` | synthetic | `python3 gate.py` |
| First-digit chi-square | `first_digit chi2 clean/tampered: 3.21 / 6.70 (critical 15.51)` | synthetic | `python3 gate.py` |
| First-two-digit chi-square | `first_two_digits chi2 clean/tampered/tampered_wide: 76.37 / 140.56 / 99.97 (critical 112.02)` | synthetic | `python3 gate.py` |
| Threshold-proximity ratio at 5000 | `threshold_proximity ratio at 5000 clean/tampered/tampered_wide/tampered_salami: 0.77 / 2.29 / 2.56 / 0.64 (limit 1.5)` | synthetic | `python3 gate.py` |
| First-two-digit expected share of cell 49 | `first_two_digits expected share of cell 49: 0.88%` | Benford formula, no ledger data (synthetic repo) | `python3 gate.py` |
| Last-cent-digit test, rejected | `last_cent_digit chi2 clean/tampered_salami: 10.36 / 3.98 (critical 16.92, df 9, not a shipped screen)` | synthetic | `python3 gate.py` |
| Code mutants killed by their named test | `code mutants killed 10/10` | code check, not data | `make mutants` |
| Unit tests | `Ran 89 tests` | code check, not data | `make test` |

Screens flagged are counted out of the five screens. Caught counts are out of the three planted ledgers. The chi-square critical values and Nigrini bands are standard conventions cited in `benford.py`, not claims of this repo.

## Quickstart

```sh
make test
```

`make selftest` runs the planted-bug check: each planted bug must make the tests fail.

## Honesty Statement

Every number in this README comes from a command shown above; rerun it to check. Where a check misses, the miss is listed under Limitations, not hidden.

## Limitations

What each screen misses on these planted patterns, read from the coverage rows above:

- The `first_digit` and `round_number_excess` screens do not catch the threshold-evasion patterns in these ledgers. Each caught 0/3 planted ledgers (narrow, widened and salami; coverage rows above). On the narrow ledger the first-digit chi-square is 6.70 against a critical value of 15.51 (chi-square line above).
- `first_two_digits` and `duplicate_concentration` catch the narrow pattern and miss the widened one. Widening the band dilutes both signals. The widened first-two-digit chi-square sits under its critical value (line above), which is the evasion.
- `threshold_proximity` catches both threshold patterns because it compares mass just under a declared threshold with an equal-width band below it. This does not depend on how wide the invented range is.
- **Every screen misses proportional salami-slicing.** A small independent skim on every row is not threshold-adjacent and barely moves the leading digits. It introduces no round or duplicate amounts. The salami ledger has every row planted and still passes as `CONFORMING`. `gate.py` asserts this miss on purpose, so the limit is printed with the other results. A last-cent-digit test was tried and rejected because it does not separate the salami ledger from the clean one. The chi-square is 10.36 on the clean ledger and 3.98 on the salami ledger. The critical value is 16.92 (row `last_cent_digit chi2` above, printed by `python3 gate.py`). The salami ledger is the more uniform of the two, so there is no signal to screen on.
- Nothing here was run on real data. The thresholds were tuned against the synthetic fixtures, so no false-positive or detection rate on real ledgers is claimed.
- A ledger below the minimum row count, including an empty or one-row ledger, is refused with an error and exit code 1. It is not given a verdict.

## Screens

| Screen | What it checks |
|---|---|
| `first_digit` | Benford first-digit conformity (MAD and chi-square) |
| `first_two_digits` | Benford first-two-digit conformity (MAD and chi-square) |
| `duplicate_concentration` | Is one amount value over-represented? |
| `round_number_excess` | Are amounts suspiciously round (exact multiples of a round base)? |
| `threshold_proximity` | Excess mass in a band just below a declared approval threshold, against a control band immediately below it |

## The planted patterns

`synthesize.generate_tampered()` takes the base ledger and overwrites a fixed fraction of rows with invented amounts, uniform inside a band just under a 5000 approval threshold. That is a classic threshold-splitting pattern. The narrow band is flagged by three screens. The widened band, same rows and same seed, evaded the original four screens and is closed by `threshold_proximity` alone. `make mutants` checks both statements: with the named screens disabled in memory, each fixture silently passes as `CONFORMING`. `generate_salami()` is the counter-case described above.

## Mutation check

`mutation_check.py` runs two kinds of check. First, it disables the catching screens in memory and shows the planted fixtures then pass silently. Second, it applies named one-line code mutants (off-by-one thresholds, flipped comparisons, a disabled screen, an inverted gate check) to a scratch copy of the repo. It reruns the whole suite there and requires the named test to be among the failures. A control run on the unmutated copy must pass first. Any surviving mutant, or one killed by a different test, exits nonzero. The mutants and their killing tests are listed in `mutation_check.py`.

## Files

- `benford.py`: expected Benford distributions, digit extraction, MAD, chi-square, Nigrini conformity bands (stdlib only).
- `synthesize.py`: seeded, deterministic clean, tampered, tampered-wide and salami ledger generators.
- `screen.py`: the five screens and the overall verdict. Refuses undersized ledgers.
- `gate.py`: runs all four fixtures, asserts the expected verdicts (typed errors, fail-closed), writes `receipts/benford-run.json`, `receipts/run-report.md` and `receipts/RESULTS.md`.
- `mutation_check.py`: the mutation check above.
- `tests/`: unit tests, including `tests/test_evasions.py` (the widened-band and salami evasions) and `tests/test_edge_ledgers.py` (empty ledgers and exact boundaries).
- `Makefile`: `test`, `mutants`, `regen`, `all`.
- `SPEC.md`: requirements with oracle commands, non-goals, traceability.
- `RUNBOOK.md`: failure modes. `docs/adr/0001-benford-screens.md`: why MAD plus chi-square, why the planted pattern evades first-digit, the `threshold_proximity` addendum, the known coverage boundary.
