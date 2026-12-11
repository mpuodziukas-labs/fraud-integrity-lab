# WORK-SIM: what a reviewer does in 60 seconds
```
cd fraud-integrity-lab
python3 gate.py            # clean ledger -> CONFORMING; tampered -> NON-CONFORMING-INVESTIGATE (screens named); exit 0
python3 mutation_check.py  # proves the catching screens are load-bearing; exit 0
make test                  # unit tests; `make all` runs tests, mutants, regen
```
What it proves: Benford (first-digit AND first-two-digit) + duplicate-concentration + round-number
screens over a ledger; a planted threshold-splitting pattern that EVADES the naive first-digit test is
caught by the deeper screens; receipts byte-stable; screening-not-accusation vocabulary throughout.
