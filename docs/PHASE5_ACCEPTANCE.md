# Phase 5 acceptance record

Date: 2026-11-27. Phase 5 is complete for the local development MVP. Phase 6 has not started. This record closes the initial screenshot, duplicate upload, current API regression and threshold-review gates; it does not certify production gameplay verification.

## Current run

From Windows PowerShell, with WSL access allowed outside the execution sandbox:

```powershell
wsl.exe -d Ubuntu -- bash /mnt/c/Users/ERGUC/Documents/ChatGPT/StreamQuest/apps/api/scripts/phase5_acceptance_checks.sh
```

The harness created a new PostgreSQL 18 cluster at `/tmp/streamquest-phase5-final-pg-5wJJZL`, bound to loopback port 55439, and database `streamquest_test`. Upgrade to head, downgrade to base and fresh upgrade to `0004_verification` passed. The complete API suite on Ubuntu Python 3.14.4 passed **49 tests, zero skips, 511 deprecation warnings in 39.41 seconds**. The temporary server stopped on exit; existing databases were untouched.

Five new PostgreSQL integration cases use real screenshots through authenticated upload, private storage, hash validation, the database queue, the real OCR worker and the private result endpoint. They verify first-place success, second-place failure, wrong-player review, mid-race review and low-resolution review. Reuploading the same bytes is rejected with HTTP 409, including after processing. Quest state remains accepted; OCR does not settle funds. Only finalized-chain state lookup is mocked in these tests. They are not complete validator-to-OCR-to-settlement flows; those belong to Phase 6.

Tesseract 5.5.3.20260724 runs as a Windows executable from WSL with English trained data at `/mnt/c/Users/ERGUC/scoop/apps/tesseract-languages/4.1.0`. Test temporary media lives on the mounted Windows drive so the executable can open it. The initial attempt used the wrong trained-data directory and returned **41 passed, 3 failed**. Correcting the environment resolved all three failures; no application behavior was weakened to pass them. Sandbox WSL access had returned `E_ACCESSDENIED`; allowed elevated execution resolved it. Docker was unnecessary.

Ruff check/format passed for `app migrations tests` and both real-fixture Python scripts (**22 files formatted**). Python compilation passed for the new review script and modified PostgreSQL tests. Existing Anchor evidence remains eight actual-validator scenarios and actual verifier/expiry API reconciliation with signatures recorded in `HANDOFF.md`; blockchain and frontend code were not changed in this closeout.

## Threshold review

```powershell
cd apps/api
python -X utf8 scripts/phase5_threshold_review.py
```

The review uses four independent source screenshots and five identity/context cases. Each original is also evaluated at 75% and 50% resolution using Lanczos resampling. These ten transformed observations are explicitly derived test inputs, not independent gameplay recordings. Fifteen OCR observations were evaluated at thresholds 55, 65 and 75: **45 evaluations, zero incorrect automatic outcomes**. Raw observations are in `PHASE5_THRESHOLD_RESULTS.json`.

| Threshold | Success | Failure | Manual review | Incorrect automatic outcomes |
| --- | --- | --- | --- | --- |
| 55 | 2 | 3 | 10 | 0 |
| 65 | 2 | 2 | 11 | 0 |
| 75 | 2 | 0 | 13 | 0 |

Decision: retain the provisional 55 engine-score cutoff for local development, with the existing result-header, expected-player and contradiction gates and mandatory verifier signature. Raising the cutoff loses correctly recognized second-place evidence in this sample and provides no demonstrated correctness improvement. This is a documented engineering review, not statistical calibration: four source images cannot estimate a false-accept rate, establish optimality or prove robustness across games, languages or layouts. Unsupported layouts and unreadable cases remain manual review. No confidence is presented as a probability.

## Deferred scope and limitations

- Only the first five rows of the supported pink `POSITION` leaderboard are scanned. A lower placement or different layout can require review.
- Screenshots cannot prove stream continuity, recording timestamps, player ownership or anti-cheat state. User-confirmed commercial permission and source attribution are recorded in the fixture README.
- A representative creator-recording corpus, adversarial evidence evaluation and production threshold calibration are release hardening, not claims made by this acceptance.
- Verifier/coordinator/upgrade authority trust, unencrypted development storage, framework deprecation warnings and the unperformed browser extension walkthrough remain documented limitations.
- Phase 6 must execute six actual validator/API integration scenarios covering single/multiple contributors, success, failure/refunds, rejection, expiry and manual review. Stop at this phase boundary and obtain the user's next approval before implementation.
