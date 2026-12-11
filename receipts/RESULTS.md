# fraud-integrity-lab results (all data synthetic)

ledger clean: rows=5000 planted=0/5000 flagged=0/5 overall=CONFORMING
ledger tampered: rows=5000 planted=60/5000 flagged=3/5 overall=NON-CONFORMING-INVESTIGATE
ledger tampered_wide: rows=5000 planted=60/5000 flagged=1/5 overall=NON-CONFORMING-INVESTIGATE
ledger tampered_salami: rows=5000 planted=5000/5000 flagged=0/5 overall=CONFORMING

screen first_digit: caught 0/3 planted ledgers (tampered=pass tampered_wide=pass tampered_salami=pass) clean=pass
screen first_two_digits: caught 1/3 planted ledgers (tampered=FLAG tampered_wide=pass tampered_salami=pass) clean=pass
screen duplicate_concentration: caught 1/3 planted ledgers (tampered=FLAG tampered_wide=pass tampered_salami=pass) clean=pass
screen round_number_excess: caught 0/3 planted ledgers (tampered=pass tampered_wide=pass tampered_salami=pass) clean=pass
screen threshold_proximity: caught 2/3 planted ledgers (tampered=FLAG tampered_wide=FLAG tampered_salami=pass) clean=pass

planted band tampered: [4950.0, 5000.0)
planted band tampered_wide: [4700.0, 5000.0)
salami skim rate per row: [0.001, 0.01)
minimum ledger rows to screen: 1146
first_two_digits expected share of cell 49: 0.88%

first_digit chi2 clean/tampered: 3.21 / 6.70 (critical 15.51)
first_two_digits chi2 clean/tampered/tampered_wide: 76.37 / 140.56 / 99.97 (critical 112.02)
threshold_proximity ratio at 5000 clean/tampered/tampered_wide/tampered_salami: 0.77 / 2.29 / 2.56 / 0.64 (limit 1.5)
last_cent_digit chi2 clean/tampered_salami: 10.36 / 3.98 (critical 16.92, df 9, not a shipped screen)
