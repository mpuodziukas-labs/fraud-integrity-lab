# ADR-0001: Benford screens: why MAD + chi-square, why threshold-splitting
evades first-digit but not first-two-digit/duplicate

## Context

`benford.py` needed a conformity statistic to decide `CONFORMING` vs
`NON-CONFORMING-INVESTIGATE` per screen. Two candidate statistics exist in
the forensic-accounting literature: Nigrini's MAD (mean absolute
deviation, averaged over all digit cells, with the standard published
conformity bands) and the classical Pearson chi-square goodness-of-fit
test. This ADR records why both are computed and reported, and, the
harder question, why `synthesize.py`'s planted threshold-splitting
pattern is tuned to evade the first-digit test but not the first-two-digit
or duplicate-concentration screens.

## Theory (3-5 lines)

Benford's law arises from scale-invariant multiplicative processes:
if `X = X1 * X2 * ... * Xn` for many independent positive random
factors, `log10(X)` tends toward a distribution that is (approximately)
uniform mod 1 by a Fourier/equidistribution argument, and the leading
digit's distribution is exactly `P(d) = log10(1 + 1/d)` in that limit,
this is why prices, populations, and financial-ledger amounts (products
of quantity × unit-cost × markups × exchange effects) tend to conform.
`synthesize.py`'s clean ledger (`exp(gauss(...))`, i.e. lognormal) is
exactly this generative shape. Threshold-splitting fraud (invented
amounts clustered just under an approval cap) is NOT scale-invariant: it
concentrates mass in a narrow absolute range, so it breaks conformity,
but the break is not always visible at every granularity.

## Decision

**Report MAD (with the Nigrini bands) AND chi-square; flag
`NON-CONFORMING-INVESTIGATE` if EITHER crosses its threshold.** MAD
averages the absolute deviation over all digit cells (9 for first-digit,
90 for first-two-digits), it is a good summary of *overall* shape but
dilutes a spike concentrated in one or a few cells, especially in the
90-cell test where the same absolute deviation gets divided by ten times
as many cells. Chi-square instead sums `(observed-expected)^2/expected`
per cell, which is highly sensitive to a spike in a *rare* cell (small
expected count in the denominator), exactly the shape a narrow-range
threshold-splitting pattern produces once amounts are further concentrated
into a handful of first-two-digit buckets. Critical values (alpha=0.05,
standard chi-square distribution table, cited as convention, not
independently re-derived): df=8 -> 15.5073 for the 9-cell first-digit
test, df=89 -> 112.022 for the 90-cell first-two-digit test.

## Why the planted pattern evades first-digit but not first-two-digit/duplicate

`synthesize.generate_tampered()` invents amounts uniform in `[4950, 5000)`;
all of them share leading digit `4`. Every one of those invented
amounts adds to the SAME first-digit cell (`4`, baseline ~9.7% of the
population under Benford), so the deviation is absorbed into an
already-large cell and stays well inside the first-digit chi-square
critical value at the tuned fraction (1.2% of rows). But within the
first-two-digit test, those same amounts land almost entirely in ONE or
two of ninety cells (`49`, baseline ~0.88%, printed by `python3 gate.py` as
`first_two_digits expected share of cell 49`), a much smaller expected
count, so the identical absolute count of invented amounts produces a
proportionally enormous `(O-E)^2/E` contribution there, tripping that
test's chi-square critical value at the same 1.2% tamper fraction. The
`duplicate_concentration` screen catches the same mechanism from a
different angle: threshold-splitting fraud tends to round invented
amounts (`TAMPER_ROUND_STEP=10`), so a handful of exact amount values
recur far more often than in a continuous lognormal population, directly
visible as duplicate-amount concentration, independent of any digit
distribution at all. `round_number_excess` is included as a third,
independent complementary check (multiples of $100) but this specific
planted pattern does not stuff round hundreds, so it does not fire here,
included for coverage of a *different* fraud shape (e.g. invoice-padding
to round figures), not because every screen must fire on every pattern.

## Consequences

- The tuned constants in `synthesize.py` (`TAMPER_FRACTION=0.012`,
  `TAMPER_LOW=4950`, `TAMPER_HIGH=5000`, `TAMPER_ROUND_STEP=10`) were
  found by an empirical sweep (see RUNBOOK.md "Re-tuning the planted
  pattern"), not derived in closed form; MAD and chi-square interact
  with the specific N=5000 sample size and cell counts in ways not worth
  hand-deriving when the actual numbers are one script away. If N or the
  tamper shape changes materially, re-run the sweep.
- Nigrini's MAD bands and the chi-square critical values above are cited
  as a widely-used forensic-accounting convention for *interpreting*
  these statistics, not independently re-derived or verified against a
  primary source in this repo; treat them as convention, not as a
  receipted claim of this codebase.

## Addendum (2026-08-23): `threshold_proximity` closes a red-team-confirmed
evasion hole

Red-teaming found that widening `synthesize.generate_tampered()`'s
invented-amount range from `[4950, 5000)` (the shipped $50-wide fixture) to
`[4700, 5000)`, same `TAMPER_FRACTION`, same seed, only the range widened
3x, dropped the `first_two_digits` chi-square from 140.56 to 99.97, under
the 112.022 critical value. At the same tamper volume, `duplicate_concentration`
also stopped firing (the wider range spreads the invented amounts over more
distinct `$10`-stepped values, diluting any single amount's share below
`DUPLICATE_CONCENTRATION_THRESHOLD`). `first_digit` and `round_number_excess`
never fired on this pattern to begin with. **All four original screens
reported `CONFORMING`**. This was a real evasion, not a hypothetical one.

The reason: both Benford tests and `duplicate_concentration` are shape
statistics over the *digit distribution* or the *exact amount values*. A
threshold-splitting fraudster who invents amounts over a wider range still
produces the same underlying signal, mass piling up just under an approval
cap, but that signal doesn't require concentrating in one first-two-digit
cell or one exact amount. It requires nothing more than: more amounts near
the threshold than the surrounding population would predict.

`threshold_proximity_screen` (in `screen.py`) tests exactly that, and only
that: for each declared approval threshold `T`, count amounts in the
proximity window `(T - band, T)` and compare to an equal-width control
window immediately below it, `(T - 2*band, T - band)`. This doesn't look at
digits or exact-value duplication at all. It's a direct excess-mass test on
where amounts cluster relative to a known business rule (an approval cap),
independent of Benford. That's precisely why it doesn't care how *wide* the
invented-amount range is: both the $50-wide and $300-wide fixtures pile
extra mass into the same proximity window.

Empirically tuned constants (`band_fraction=0.06`, `ratio_threshold=1.5`,
against the shipped fixtures, N=5000, thresholds `{1000, 5000, 10000}`):

| Fixture | ratio at T=1000 | ratio at T=5000 | ratio at T=10000 | flagged? |
|---|---|---|---|---|
| clean | 0.74 | 0.77 | 1.21 | no |
| tampered (narrow, $50) | 0.75 | 2.29 | 1.21 | yes (T=5000) |
| tampered-wide ($300) | 0.75 | 2.56 | 1.21 | yes (T=5000) |

Margin: clean's worst-case ratio (1.21 at T=10000, where the control window
happens to be sparser) sits comfortably under `ratio_threshold=1.5`; both
tampered fixtures clear it by ≥50% at the threshold the pattern actually
targets. `THRESHOLD_PROXIMITY_MIN_CONTROL=5` guards against flagging on
small-sample noise at a threshold with too few control-window points to
compare against.

`mutation_check.py` checks that this screen is the one doing the work: disabling
`threshold_proximity` alone (leaving the three original screens active)
reproduces the pre-fix evasion on `tampered-wide.csv`; it falls back to
`CONFORMING`.

## Known coverage boundary: proportional salami-slicing evades everything
here

Red-teaming also confirmed a second, structurally different evasion:
`synthesize.generate_salami()` skims every row by an independent random
rate in `[0.1%, 1%)`, a small multiplicative shrink, not a subset overwrite.
No screen in this module catches it, at any rate in that range:

- **Not threshold-adjacent.** The skim doesn't push amounts toward any
  particular value, let alone a round-number approval cap, so `threshold_proximity`
  has nothing to lock onto.
- **Barely perturbs digit distributions.** Multiplying by a factor near 1.0
  is a small, near-continuous shift in `log10(amount)`. Benford's law is a
  statement about *scale-invariant* processes; a near-1 multiplicative
  perturbation stays inside that invariance for both the first-digit and
  first-two-digit tests at these skim rates.
- **No round numbers or duplicates introduced.** The skim rate is
  continuous and independently random per row, so the resulting amounts
  stay as "random-looking" as the clean population, so `round_number_excess`
  and `duplicate_concentration` have nothing to fire on.
- **A last-cent-digit uniformity test was tried and rejected**, not
  shipped: measured chi-square (df=9, critical 16.919) was 10.36 on the
  clean fixture and 3.98 on the salami fixture (both printed by
  `python3 gate.py` as `last_cent_digit chi2`); the salami fixture's cents
  are *more* uniform than clean's, not less. There is no discriminating
  signal here: the clean fixture's cents are already close to uniform
  (rounding a continuous random amount to 2 decimals does that on its own),
  so a proportional skim doesn't move the statistic in a detectable
  direction. Shipping this screen would either never fire (useless) or, if
  tightened to fire on marginal cases, throw false positives on real
  clean-but-noisy financial data. **Not shipped, by design**. See the
  gate discipline rule below.

This is documented, not silently accepted: `gate.py::check_salami` asserts
`fixtures/tampered-salami.csv` stays `CONFORMING` as a fail-closed guard on
this exact claim; if that ever flips, it means either a screen changed
enough to accidentally catch it (worth investigating for false-positive
risk before celebrating) or this ADR needs updating before the code does.

**This is the operating discipline for every future screen added to this
lab: a screen ships only when it discriminates the tampered fixture from
the clean fixture with real margin (see the ratio table above); if a
candidate can't do that without also risking false positives on legitimate
data, it gets documented as a known limitation instead of faked into the
gate.** Screening produces leads, not proof: the honest boundary of what a
screen catches is as much a deliverable as the screen itself.
