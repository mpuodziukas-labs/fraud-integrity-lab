# RUNBOOK: fraud-integrity-lab

## SLO

`python3 gate.py` is the reviewer-facing contract: generates ~5,000-row
seeded synthetic ledgers, runs five screens over each, writes a receipt.
Runtime 0.13 s measured on a laptop, one run (no I/O beyond one CSV-shaped write; no
external services).

## Failure modes

| Symptom | Root cause | Detection | Response |
|---|---|---|---|
| `gate.py` exits 1 on the clean fixture | A screen threshold drifted (e.g. `screen.py`'s `DUPLICATE_CONCENTRATION_THRESHOLD` or `ROUND_NUMBER_THRESHOLD` tightened) or `benford.py`'s Nigrini bands / chi-square critical values were edited | `gate.py`'s `check_clean` raises `UnexpectedVerdictError` with the offending `flagged_screens` named | Re-run `python3 -c "import synthesize,screen; print(screen.run_screens(synthesize.generate_clean()))"` to see which screen fired and by how much; revert the threshold change or re-tune per the empirical method in `docs/adr/0001-benford-screens.md` |
| `gate.py` exits 1 on the tampered fixture (overall stays `CONFORMING`) | A screen was weakened, `synthesize.py`'s `TAMPER_FRACTION`/`TAMPER_LOW`/`TAMPER_HIGH`/`TAMPER_ROUND_STEP` was changed without re-tuning, or the RNG seed changed | `check_tampered` raises `UnexpectedVerdictError` | Run `python3 mutation_check.py` to confirm the screens are still load-bearing; if the fixture itself changed, re-run the empirical sweep (see ADR) to find a fraction/range that clears the `first_two_digits` chi-square critical value while staying under `first_digit`'s |
| `gate.py` flags `first_digit` on the tampered fixture (should never happen) | The planted pattern's tuning has drifted: too large a `TAMPER_FRACTION`, or too wide a `TAMPER_LOW`/`TAMPER_HIGH` range, is now also spiking the coarse first-digit test | `check_tampered` explicitly raises `UnexpectedVerdictError` on this exact condition (see `gate.py::check_tampered`) | This is a design regression, not a bug in the screens, the ADR's "evades first-digit" claim is now false for the shipped fixture. Re-tune `synthesize.py`'s constants down (smaller fraction and/or narrower range) until `first_digit`'s chi-square stays under `benford.CHI_SQUARE_CRITICAL["first_digit"]` (15.5073) |
| `mutation_check.py` exits 1 at "baseline" | `screen.run_screens` no longer flags the tampered fixture even with real screens active | Same as "gate.py exits 1 on tampered fixture" above | Investigate `screen.py` for an accidental threshold/logic change |
| `mutation_check.py` exits 1 at "MUTATED but still flagged" (vacuous test) | Some OTHER screen (not `first_two_digits`/`duplicate_concentration`) is now catching the tampered fixture, meaning those two screens are no longer load-bearing for this fixture | Printed `flagged_screens` in the MUTATED step names which screen is doing the catching instead | Either the fixture changed in a way that also trips `round_number_excess`/`first_digit` (re-verify against ADR intent), or a screen's threshold became too aggressive (false-positive risk on real data), investigate before shipping |
| Receipts differ across two `python3 gate.py` runs | Non-determinism leaked into `synthesize.py` (unseeded `random` call) or into `screen.py`/`benford.py` (e.g. dict iteration order depending on insertion order across a non-deterministic upstream) | `diff receipts/benford-run.json <(python3 gate.py && cat receipts/benford-run.json)` | `synthesize.py` uses `random.Random(seed)` / `random.Random(seed+1)` / `random.Random(seed+2)` exclusively, any new randomness must be seeded from `SEED`, never from an unseeded global `random` call |
| `python3 -m unittest discover -s tests` reports fewer than 40 tests | A test file failed to import (check for a stray syntax error) or `tests/__init__.py` is missing | Run with `-v` and read the traceback; `ModuleNotFoundError` on `tests.test_X` means `tests/__init__.py` is missing or the module has an import-time error | Restore `tests/__init__.py`; fix the import-time error named in the traceback |

## Re-tuning the planted pattern

If `synthesize.py`'s constants (`TAMPER_FRACTION`, `TAMPER_LOW`,
`TAMPER_HIGH`, `TAMPER_ROUND_STEP`) ever need to change, re-run the
empirical sweep before touching `gate.py`'s expectations:

```
python3 -c "
import synthesize, benford
amounts = [r['amount'] for r in synthesize.generate_tampered()]
fd = benford.run_first_digit_test(amounts)
ftd = benford.run_first_two_digit_test(amounts)
print('first_digit chi2=%.2f (crit %.4f)' % (fd['chi_square'], benford.CHI_SQUARE_CRITICAL['first_digit']))
print('first_two_digits chi2=%.2f (crit %.4f)' % (ftd['chi_square'], benford.CHI_SQUARE_CRITICAL['first_two_digits']))
"
```

Target: `first_digit` chi-square comfortably under its critical value,
`first_two_digits` chi-square comfortably over its critical value.
