# SPEC: fraud-integrity-lab

Synthetic-data screening lab. Stdlib Python, no network, no real data. It shows, for a reviewer, which planted ledger patterns five statistical screens catch and which they miss.

## Problem

Statistical screens over ledger amounts (Benford digit tests, duplicate and round-number concentration, mass just under an approval threshold) are easy to demo and easy to oversell. A screen that is only described cannot be trusted, and a miss that is not stated reads as coverage. This lab runs the screens on seeded synthetic ledgers, prints what each catches and misses, and fails when a stated figure stops matching the code.

## Non-goals

- Screening, not detection. A flag is a lead for a human reviewer, never a finding of fraud, and the code never emits the word as a verdict.
- Synthetic only. Nothing here was tuned or tested on real ledgers, so no false-positive or detection rate on real data is claimed.
- Proportional salami-slicing (a 0.1% to 1% skim on every row) is a known miss: it passes every screen as `CONFORMING`. See R5.
- Ledgers under the minimum size are not screened. See R6 and R7.

## Requirements

Each requirement names the command whose output decides it. A test covers a requirement with the tag `covers: R<n>` in a comment or docstring. Unit-test oracles print `Ran N tests` and `OK` on stderr.

- **R1** Five statistical screens (`first_digit`, `first_two_digits`, `duplicate_concentration`, `round_number_excess`, `threshold_proximity`) run over seeded synthetic ledgers and each returns `CONFORMING` or `NON-CONFORMING-INVESTIGATE`. Oracle: `python3 -m unittest tests.test_screen` prints `Ran 10 tests` then `OK`.
- **R2** On the shipped synthetic fixtures the clean ledger is not flagged. Oracle: `python3 gate.py` prints `ledger clean: rows=5000 planted=0/5000 flagged=0/5 overall=CONFORMING`.
- **R3** The planted narrow threshold-splitting pattern is flagged. Oracle: `python3 gate.py` prints `ledger tampered: rows=5000 planted=60/5000 flagged=3/5 overall=NON-CONFORMING-INVESTIGATE`.
- **R4** The widened pattern is flagged by `threshold_proximity` alone. Oracle: `python3 gate.py` prints `ledger tampered_wide: rows=5000 planted=60/5000 flagged=1/5 overall=NON-CONFORMING-INVESTIGATE`.
- **R5** Known miss, receipted: proportional salami-slicing passes every screen as `CONFORMING`, and the gate asserts this miss so it cannot be hidden. Oracle: `python3 gate.py` prints `ledger tampered_salami: rows=5000 planted=5000/5000 flagged=0/5 overall=CONFORMING`.
- **R6** Ledgers under the minimum size (`screen.MIN_RECORDS`), including empty and one-row ledgers, are refused with an error and exit code 1, never given a verdict. Oracle: `python3 -m unittest tests.test_edge_ledgers` prints `Ran 16 tests` then `OK`.
- **R7** The minimum size is derived, not chosen: the smallest n at which every one of the 90 first-two-digit Benford cells has an expected count of at least 5 (the usual chi-square validity rule of thumb). The scarcest cell is 99 at log10(100/99), so ceil(5 / log10(100/99)) = 1146. `tests/test_min_records.py` recomputes it independently. Oracle: `python3 gate.py` prints `minimum ledger rows to screen: 1146`.
- **R8** No screen verdict contains the word fraud. Oracle: `python3 -m unittest tests.test_screen.TestRunScreens.test_verdict_never_uses_the_word_fraud` prints `Ran 1 test` then `OK`.
- **R9** Every figure in the README is a line printed by a command in this repo, and the README unit-test count matches the number of tests `make test` runs. Oracle: `python3 -m unittest tests.test_gate` prints `Ran 22 tests` then `OK`.
- **R10** Receipts are byte-identical across runs. Oracle: `python3 gate.py` run twice, then `shasum receipts/benford-run.json receipts/run-report.md receipts/RESULTS.md` prints the same three hashes both times.
- **R11** Ledgers are seeded and deterministic, and every generated row carries a synthetic label. Oracle: `python3 -m unittest tests.test_synthesize` prints `Ran 15 tests` then `OK`.
- **R12** Every named code mutant is killed by its named test. Oracle: `make mutants` prints `[mutation-check] PASS: in-memory proofs 2/2, code mutants killed 10/10`.
- **R13** The code imports only the standard library and no network module. Oracle: `python3 -m unittest tests.test_repo_claims.TestStdlibOnlyNoNetwork` prints `Ran 1 test` then `OK`.
- **R14** Every requirement in this file is covered by a tagged test, and every test tag names a real requirement. Oracle: `python3 tools/spec_trace.py SPEC.md tests` prints `spec-trace: GREEN requirements covered 14/14`.

## Edge cases

| case | expected | requirement | checked by |
|---|---|---|---|
| empty ledger, header-only file, one-row file | refused, exit 1, message names the minimum | R6 | `python3 -m unittest tests.test_edge_ledgers` |
| one row below the minimum | refused | R6 | `python3 -m unittest tests.test_edge_ledgers.TestRefuseInsufficientLedgers.test_one_below_minimum_is_refused` |
| exactly the minimum rows | screened | R6, R7 | `python3 -m unittest tests.test_edge_ledgers` |
| duplicate or round share exactly at its threshold | `CONFORMING` | R1 | `python3 -m unittest tests.test_edge_ledgers` |
| proximity ratio exactly at its limit | `CONFORMING` | R1 | `python3 -m unittest tests.test_edge_ledgers` |
| amount exactly at the threshold | outside the proximity window | R1 | `python3 -m unittest tests.test_edge_ledgers` |
| control window below its minimum point count | skipped, not flagged | R1 | `python3 -m unittest tests.test_edge_ledgers` |

## Failure modes (pre-mortem)

Assume the repo was found misleading six months from now. The likely causes, and the check that prevents each:

| cause | check |
|---|---|
| a screen threshold drifts and the clean ledger is flagged | `python3 -m unittest tests.test_gate.TestCheckClean`: a flagged clean ledger is rejected, so `gate.py` fails (R2) |
| a screen is weakened and a planted pattern passes | `make mutants` disables the screens in memory and applies named code mutants (R12) |
| a README figure drifts from the gate output | `tests/test_gate.py` compares README rows to gate lines (R9) |
| a miss is quietly dropped from the claims | `python3 gate.py` asserts the salami miss (R5) |
| a requirement loses its test | `tests/test_spec_trace.py` fails `make test` (R14) |

## Latency budget

`python3 gate.py`: under 5 seconds on a laptop (0.13 s measured, one run). `make test`: under 10 seconds (0.7 s measured, 89 tests, one run). `make mutants`: under 60 seconds (7.4 s measured, one run). Standard library only.

## Traceability

`python3 tools/spec_trace.py --table` prints the requirement-to-test map. `make test` runs it through `tests/test_spec_trace.py` and fails on any uncovered requirement or unknown tag.

Commands:

```
make test       # unittest discover
make mutants    # mutation proof
make regen      # run the gate, rewrite receipts
make all        # all three
```

## Limits

- Synthetic data only. The thresholds were tuned against the synthetic fixtures.
- "All three from a fresh clone" (`make all`) is not exercised by a test in this repo, so it is not a requirement.
- The chi-square critical values and Nigrini bands are standard conventions cited in `benford.py`, not claims of this repo.
