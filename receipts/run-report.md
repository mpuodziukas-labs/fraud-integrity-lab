# fraud-integrity-lab run report

CLEAN: 5000 records, overall_verdict=CONFORMING, flagged=[]

TAMPERED: 5000 records, tamper_fraction=1.2%, overall_verdict=NON-CONFORMING-INVESTIGATE, flagged=['first_two_digits', 'duplicate_concentration']

first_digit chi2 (clean/tampered): 3.21 / 6.70 (critical 15.51)
first_two_digits chi2 (clean/tampered): 76.37 / 140.56 (critical 112.02)
