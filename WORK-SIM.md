# Reviewer path
```
cd fraud-integrity-lab
python3 gate.py            # clean ledger -> CONFORMING; tampered -> NON-CONFORMING-INVESTIGATE (screens named); exit 0
python3 mutation_check.py  # disables the catching screens in memory and checks the planted ledgers then pass; exit 0
make test                  # unit tests; `make all` runs tests, mutants, regen
```
What it shows on the synthetic ledgers: five screens (first-digit, first-two-digit, duplicate concentration, round-number excess, threshold proximity) run over each ledger. A planted threshold-splitting pattern that the first-digit test misses is flagged by first_two_digits, duplicate_concentration and threshold_proximity. Receipts are byte-identical across runs. Verdicts use only CONFORMING and NON-CONFORMING-INVESTIGATE.
