# Controls

This is a control template, not an operating control. Each row names a NIST control this repo supports and the command that shows it. "Supports" means the repo is evidence toward the control. It does not mean that any system has put the control in place or that the control works there.

<!-- controls:begin sha=ca028818 -->
| framework | control | control title | what this repo does | proving command |
|---|---|---|---|---|
| NIST SP 800-53 Rev 5 | SA-11 | Developer Testing and Evaluation | Tests threshold-exact and minimum-size ledger edge cases against the screens. | `python3 -m unittest tests.test_edge_ledgers` |
| NIST SP 800-53 Rev 5 | SI-10 | Information Input Validation | Refuses a ledger one row below the minimum instead of returning a verdict. | `python3 -m unittest tests.test_edge_ledgers.TestRefuseInsufficientLedgers.test_one_below_minimum_is_refused` |
| NIST SP 800-53 Rev 5 | SA-11(7) | Verify Scope of Testing and Evaluation | Disables screens and applies named code mutants, requiring the planted patterns to pass unflagged only when broken. | `make mutants` |
| NIST SSDF (SP 800-218) | PW.8 | Test Executable Code to Identify Vulnerabilities | Exits 1 if the clean ledger is flagged or a planted ledger passes where it should be caught. | `python3 gate.py` |
<!-- controls:end -->

The OSCAL file [controls/assessment-results.json](controls/assessment-results.json) also holds the 3 SP 800-53 and AI RMF rows. The receipts-to-oscal tool wrote it in OSCAL 1.1.x from one run of each command. It leaves out the CSF 2.0, SSDF and AI 600-1 rows, because the tool reads only SP 800-53 and AI RMF ids. A script writes this page. To change it, edit the row source and rebuild.
