# SPEC: fraud-integrity-lab

Synthetic-data screening lab. Stdlib Python, no network, no real data.

## What it claims

- Five statistical screens (`first_digit`, `first_two_digits`, `duplicate_concentration`, `round_number_excess`, `threshold_proximity`) run over seeded synthetic ledgers and each returns `CONFORMING` or `NON-CONFORMING-INVESTIGATE`.
- On the shipped synthetic fixtures the clean ledger is not flagged, the planted narrow threshold-splitting pattern is flagged, and the widened pattern is flagged by `threshold_proximity` alone.
- Every figure in the README is printed by a command in this repo. Receipts are byte-identical across runs.

## What it does not claim

- Screening, not detection. A flag is a lead for a human reviewer, never a finding of fraud, and the code never emits the word as a verdict.
- Synthetic only. Nothing here was tuned or tested on real ledgers, so no false-positive or detection rate on real data is claimed.
- Known miss, receipted: proportional salami-slicing (a 0.1% to 1% skim on every row) passes every screen as `CONFORMING`. The gate asserts this miss so it cannot be hidden.
- Ledgers under the minimum size (`screen.MIN_RECORDS`) are refused with an error, never given a verdict. The value is derived, not chosen: the smallest n at which every one of the 90 first-two-digit Benford cells has an expected count of at least 5 (the usual chi-square validity rule of thumb). The scarcest cell is 99 at log10(100/99), so ceil(5 / log10(100/99)) = 1146. `tests/test_min_records.py` recomputes it independently.

## Success criteria

All binary. Each row passes only if the command exits 0.

| Criterion | Command |
|---|---|
| Unit tests pass | `make test` |
| Every named code mutant is killed by its named test | `make mutants` |
| Receipts regenerate and leave the tracked tree unchanged | `make regen` |
| All three from a fresh clone | `make all` |
| Clean ledger CONFORMING, tampered flagged, salami stays CONFORMING | `python3 gate.py` |
| Empty and one-row ledgers are refused, exit 1 | `python3 -m unittest tests.test_edge_ledgers` |
| README numbers are lines the gate prints | `python3 -m unittest tests.test_gate` |
