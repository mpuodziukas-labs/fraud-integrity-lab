# ADR-0001: Benford screens — why MAD + chi-square, why threshold-splitting
evades first-digit but not first-two-digit/duplicate

## Context

`benford.py` needed a conformity statistic to decide `CONFORMING` vs
`NON-CONFORMING-INVESTIGATE` per screen. Two candidate statistics exist in
the forensic-accounting literature: Nigrini's MAD (mean absolute
deviation, averaged over all digit cells, with the standard published
conformity bands) and the classical Pearson chi-square goodness-of-fit
test. This ADR records why both are computed and reported, and — the
harder question — why `synthesize.py`'s planted threshold-splitting
pattern is tuned to evade the first-digit test but not the first-two-digit
or duplicate-concentration screens.

## Theory (3-5 lines)

Benford's law arises from scale-invariant multiplicative processes:
if `X = X1 * X2 * ... * Xn` for many independent positive random
factors, `log10(X)` tends toward a distribution that is (approximately)
uniform mod 1 by a Fourier/equidistribution argument, and the leading
digit's distribution is exactly `P(d) = log10(1 + 1/d)` in that limit —
this is why prices, populations, and financial-ledger amounts (products
of quantity × unit-cost × markups × exchange effects) tend to conform.
`synthesize.py`'s clean ledger (`exp(gauss(...))`, i.e. lognormal) is
exactly this generative shape. Threshold-splitting fraud (invented
amounts clustered just under an approval cap) is NOT scale-invariant — it
concentrates mass in a narrow absolute range — so it breaks conformity,
but the break is not always visible at every granularity.

## Decision

**Report MAD (with the Nigrini bands) AND chi-square; flag
`NON-CONFORMING-INVESTIGATE` if EITHER crosses its threshold.** MAD
averages the absolute deviation over all digit cells (9 for first-digit,
90 for first-two-digits) — it is a good summary of *overall* shape but
dilutes a spike concentrated in one or a few cells, especially in the
90-cell test where the same absolute deviation gets divided by ten times
as many cells. Chi-square instead sums `(observed-expected)^2/expected`
per cell, which is highly sensitive to a spike in a *rare* cell (small
expected count in the denominator) — exactly the shape a narrow-range
threshold-splitting pattern produces once amounts are further concentrated
into a handful of first-two-digit buckets. Critical values (alpha=0.05,
standard chi-square distribution table, cited as convention — not
independently re-derived): df=8 -> 15.5073 for the 9-cell first-digit
test, df=89 -> 112.022 for the 90-cell first-two-digit test.

## Why the planted pattern evades first-digit but not first-two-digit/duplicate

`synthesize.generate_tampered()` invents amounts uniform in `[4950, 5000)`
— all of them share leading digit `4`. Every one of those invented
amounts adds to the SAME first-digit cell (`4`, baseline ~9.7% of the
population under Benford), so the deviation is absorbed into an
already-large cell and stays well inside the first-digit chi-square
critical value at the tuned fraction (1.2% of rows). But within the
first-two-digit test, those same amounts land almost entirely in ONE or
two of ninety cells (`49`, baseline ~0.88%) — a much smaller expected
count, so the identical absolute count of invented amounts produces a
proportionally enormous `(O-E)^2/E` contribution there, tripping that
test's chi-square critical value at the same 1.2% tamper fraction. The
`duplicate_concentration` screen catches the same mechanism from a
different angle: threshold-splitting fraud tends to round invented
amounts (`TAMPER_ROUND_STEP=10`), so a handful of exact amount values
recur far more often than in a continuous lognormal population — directly
visible as duplicate-amount concentration, independent of any digit
distribution at all. `round_number_excess` is included as a third,
independent complementary check (multiples of $100) but this specific
planted pattern does not stuff round hundreds, so it does not fire here —
included for coverage of a *different* fraud shape (e.g. invoice-padding
to round figures), not because every screen must fire on every pattern.

## Consequences

- The tuned constants in `synthesize.py` (`TAMPER_FRACTION=0.012`,
  `TAMPER_LOW=4950`, `TAMPER_HIGH=5000`, `TAMPER_ROUND_STEP=10`) were
  found by an empirical sweep (see RUNBOOK.md "Re-tuning the planted
  pattern"), not derived in closed form — MAD and chi-square interact
  with the specific N=5000 sample size and cell counts in ways not worth
  hand-deriving when the actual numbers are one script away. If N or the
  tamper shape changes materially, re-run the sweep.
- Nigrini's MAD bands and the chi-square critical values above are cited
  as a widely-used forensic-accounting convention for *interpreting*
  these statistics, not independently re-derived or verified against a
  primary source in this repo — treat them as convention, not as a
  receipted claim of this codebase.
