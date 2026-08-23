"""Benford's Law screening primitives: expected distributions, digit extraction,
MAD (mean absolute deviation) and chi-square conformity statistics, and the
Nigrini MAD conformity bands.

Screening framing: these statistics flag numeric patterns worth a closer look.
They are leads, not accusations (AU-C 240 discipline — see README.md).
"""
import math

# Nigrini MAD conformity bands (Nigrini, "Forensic Analytics", standard convention
# cited across the forensic-accounting literature). Cited here as a convention for
# interpreting MAD magnitude — NOT independently re-derived or receipted as a claim
# of this codebase's own; see docs/adr/0001-benford-screens.md.
#
# First-digit test (9 cells):
#   0.000-0.006  close conformity
#   0.006-0.012  acceptable conformity
#   0.012-0.015  marginally acceptable conformity
#   > 0.015      nonconformity
#
# First-two-digits test (90 cells, thresholds ~1/10th scale of the first-digit
# bands to reflect the larger cell count):
#   0.0000-0.0012  close conformity
#   0.0012-0.0018  acceptable conformity
#   0.0018-0.0022  marginally acceptable conformity
#   > 0.0022       nonconformity
# Chi-square critical values, alpha=0.05, cited from the standard chi-square
# distribution table (same "convention, not receipted claim" treatment as the
# Nigrini MAD bands above): df=8 for the 9-cell first-digit test, df=89 for the
# 90-cell first-two-digit test.
CHI_SQUARE_CRITICAL = {
    "first_digit": 15.5073,
    "first_two_digits": 112.022,
}

_MAD_BANDS = {
    "first_digit": [
        (0.006, "close conformity"),
        (0.012, "acceptable conformity"),
        (0.015, "marginally acceptable conformity"),
    ],
    "first_two_digits": [
        (0.0012, "close conformity"),
        (0.0018, "acceptable conformity"),
        (0.0022, "marginally acceptable conformity"),
    ],
}


def expected_first_digit():
    """Benford first-digit expected proportions, digits '1'..'9'."""
    return {str(d): math.log10(1 + 1 / d) for d in range(1, 10)}


def expected_first_two_digits():
    """Benford first-two-digit expected proportions, '10'..'99' (90 cells)."""
    return {str(d): math.log10(1 + 1 / d) for d in range(10, 100)}


def first_digit(amount):
    """Leading significant digit of abs(amount) as a string '1'..'9', or None if amount is 0."""
    amount = abs(amount)
    if amount == 0:
        return None
    while amount < 1:
        amount *= 10
    while amount >= 10:
        amount /= 10
    return str(int(amount))


def first_two_digits(amount):
    """Leading two significant digits of abs(amount) as a string '10'..'99',
    or None if amount has fewer than two significant digits (e.g. 1.0 -> '10' is
    ambiguous with a bare single digit; amounts with only one significant digit
    return None)."""
    amount = abs(amount)
    if amount == 0:
        return None
    scaled = amount
    while scaled < 10:
        scaled *= 10
    while scaled >= 100:
        scaled /= 10
    digits = int(scaled)
    # Reject values that are exact single-significant-digit numbers (e.g. 1.0, 90)
    # scaled to a trailing-zero two-digit form with no real second significant digit.
    remainder = amount
    while remainder != 0 and remainder < 1:
        remainder *= 10
    while remainder >= 10:
        remainder /= 10
    # a value like 1.0 or 9 or 90 has no second significant digit
    frac_check = amount
    # normalize to [1, 10) then check if it's an integer with implied single digit
    norm = amount
    while norm >= 10:
        norm /= 10
    while norm < 1:
        norm *= 10
    if abs(norm - round(norm)) < 1e-9 and round(norm) == norm:
        # e.g. norm == 1.0 exactly (amount was 1, 10, 100...) -> no 2nd sig digit
        return None
    return str(digits)


def mean_absolute_deviation(observed, expected):
    """MAD = mean(|observed_p - expected_p|) over all cells in expected."""
    diffs = [abs(observed.get(k, 0.0) - expected[k]) for k in expected]
    return sum(diffs) / len(diffs)


def chi_square_statistic(observed_counts, expected_counts):
    """Pearson chi-square statistic: sum((O-E)^2 / E) over all cells in expected_counts."""
    total = 0.0
    for k, e in expected_counts.items():
        o = observed_counts.get(k, 0)
        if e > 0:
            total += (o - e) ** 2 / e
    return total


def nigrini_band(mad, test="first_digit"):
    """Map a MAD value to its Nigrini conformity band label for the given test."""
    for threshold, label in _MAD_BANDS[test]:
        if mad < threshold:
            return label
    return "nonconformity"


def _run_test(amounts, digit_fn, expected_fn, test_name):
    expected = expected_fn()
    n = len(amounts)
    counts = {k: 0 for k in expected}
    skipped = 0
    for a in amounts:
        d = digit_fn(a)
        if d is None or d not in counts:
            skipped += 1
            continue
        counts[d] += 1
    used = n - skipped
    observed = {k: (counts[k] / used if used else 0.0) for k in expected}
    expected_counts = {k: expected[k] * used for k in expected}
    mad = mean_absolute_deviation(observed, expected)
    chi2 = chi_square_statistic(counts, expected_counts)
    band = nigrini_band(mad, test=test_name)
    # Verdict trips on EITHER signal: the Nigrini MAD band reaching "nonconformity",
    # or chi-square crossing its standard critical value. MAD alone can miss a
    # concentrated spike (it averages over all cells); chi-square is far more
    # sensitive to a spike concentrated in a low-base-rate cell, which is exactly
    # the shape a threshold-splitting pattern produces in the finer-grained
    # first-two-digit test (see docs/adr/0001-benford-screens.md).
    chi2_flag = chi2 > CHI_SQUARE_CRITICAL[test_name]
    verdict = "NON-CONFORMING-INVESTIGATE" if (band == "nonconformity" or chi2_flag) else "CONFORMING"
    return {
        "test": test_name,
        "n_used": used,
        "n_skipped": skipped,
        "mad": mad,
        "chi_square": chi2,
        "band": band,
        "verdict": verdict,
    }


def run_first_digit_test(amounts):
    return _run_test(amounts, first_digit, expected_first_digit, "first_digit")


def run_first_two_digit_test(amounts):
    return _run_test(amounts, first_two_digits, expected_first_two_digits, "first_two_digits")
