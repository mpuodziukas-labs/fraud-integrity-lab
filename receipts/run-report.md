# fraud-integrity-lab run report

CLEAN: 5000 records, overall_verdict=CONFORMING, flagged=[]

TAMPERED (narrow band, $50-wide): 5000 records, tamper_fraction=1.2%, overall_verdict=NON-CONFORMING-INVESTIGATE, flagged=['first_two_digits', 'duplicate_concentration', 'threshold_proximity']

TAMPERED-WIDE (widened band, $300-wide, same fraction/seed -- red-team-confirmed evasion of the original four screens): 5000 records, overall_verdict=NON-CONFORMING-INVESTIGATE, flagged=['threshold_proximity']

TAMPERED-SALAMI (proportional skim on every row -- red-team-confirmed, documented KNOWN LIMITATION, not fixed): 5000 records, overall_verdict=CONFORMING, flagged=[]

first_digit chi2 (clean/tampered): 3.21 / 6.70 (critical 15.51)
first_two_digits chi2 (clean/tampered/tampered-wide): 76.37 / 140.56 / 99.97 (critical 112.02)
