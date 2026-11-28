# AI-assisted gameplay verification

**Phase 5 complete:** private evidence intake, bounded OCR, GTA V `RACE_WIN`, review and verifier/expiry reconciliation passed the local-development acceptance gate. Current API suite: 49 passed, zero skips, 511 warnings, including real screenshot upload-to-worker/PostgreSQL/duplicate checks. Threshold review is documented in `docs/PHASE5_ACCEPTANCE.md`. The 55 cutoff remains provisional and uncalibrated; Phase 6 has not started.

```mermaid
flowchart LR
  Upload --> Validate[Magic bytes size pixels duration and deadlines]
  Validate --> Store[Private local object and SHA-256]
  Store --> Queue[PostgreSQL verification job]
  Queue --> Frames[At most 12 FFmpeg frames]
  Frames --> Image[Grayscale and contrast normalization]
  Image --> OCR[Tesseract TSV observations]
  OCR --> Adapter[GTA5Adapter]
  Adapter --> Rules[Deterministic RACE_WIN rules]
  Rules --> Success
  Rules --> Failure
  Rules --> Review[Manual review]
  Success --> Prepare[Authorized verifier instruction]
  Failure --> Prepare
  Review --> Admin[Admin decision before chain deadline]
  Admin --> Prepare
  Review --> Timeout[Permissionless on-chain expiry]
  Prepare --> Finalized[Finalized signature reconciliation]
  Timeout --> Refund[Quest becomes refundable]
  Finalized --> Refund
```

## Upload and storage

`POST /api/v1/quests/{id}/evidence` accepts a raw request body and the headers `Content-Type`, `X-Capture-Started-At`, and `X-Capture-Ended-At`. The authenticated wallet must be the designated streamer, and both the API projection and finalized Quest account must be `ACCEPTED`. Capture timestamps must be timezone-aware, begin after on-chain acceptance, and end before the on-chain completion deadline. Submission must be before the verification deadline.

Supported content signatures are PNG, JPEG, WebP, MP4 and WebM. Images are limited to 10 MiB and 40 million pixels; animated images are rejected. Videos are limited to 50 MiB and 120 seconds. Video uploads require working `ffprobe` and OCR processing requires `ffmpeg` and Tesseract with English trained data. The MIME header must match file contents. An evidence package is accepted once per quest; SHA-256 reuse is rejected across all quests. The object key is random, the original filename is discarded, private content routes require a streamer/uploader/admin session, and API responses/events never expose storage paths.

The current storage adapter is a private local filesystem directory configured by `STREAMQUEST_EVIDENCE_STORAGE_DIR`. It is not a production object store and does not encrypt data at rest; use an OS-protected local directory for development. Production requires a private object-store adapter, encryption, retention/deletion policy, malware scanning and request-level rate limits before untrusted public uploads.

Capture timestamps and expected in-game name are user-provided claims, not proof of recording time or identity. The expected player name is included in the browser's canonical rules JSON; the API hashes that exact JSON and checks it against the on-chain `rules_hash` before storing metadata. The hash proves the metadata was not changed relative to that quest hash; it does not prove that the original footage is authentic.

## Bounded OCR and current rules

Run `python -m app.verification_worker` for a polling worker, or append `--once` to process at most one queued job. PostgreSQL row locks with `SKIP LOCKED` allow multiple workers; a processing lease older than ten minutes can be reclaimed. The worker rehashes the stored file before use. FFmpeg samples at most 12 frames and scales them to a maximum 1600-pixel side. Images and frames are grayscaled, contrast-normalized, and passed to Tesseract TSV mode with a per-frame time limit. For at most two detected result-table frames, the worker also checks for the GTA pink `POSITION` band, OCRs the header and upscales player-name cells for the first five rows. Each region OCR call is limited to two seconds. Raw OCR rows and extracted table observations are kept in the private verification result for streamer/admin/verifier access only.

`GTA5Adapter` currently supports only `gta5/RACE_WIN`. The native-table path requires the pink results header and OCR-visible `POSITION` label, then matches the configured player in a row. The player's position comes from the row order under that header. It compares the OCR score for the header and matched player-name crop and uses the lower score; the full-frame mean is preserved separately as `frame_ocr_confidence`. A clear first-place row returns `SUCCESS`; another positive position returns `FAILURE`. Only the first five rows are scanned; unrecognized or lower rows remain in manual review. The older text-marker path remains available for other readable formats. Missing or unconfigured player identity, no result table/position, low OCR confidence, or contradictory frame observations returns `MANUAL_REVIEW`. The 55-point threshold is still provisional. OCR scores are **uncalibrated engine scores**, not probabilities that the result is correct.

The adapter's deterministic decision does not verify gameplay authenticity, anti-cheat state, stream continuity, or video metadata. It must not decide from a title or a HUD position during a race. Only a completed result screen and the expected player's result row are eligible. OCR engine, media or storage errors produce manual review; they never turn into success.

## Review and on-chain authority

Clear OCR decisions become `decision_ready`; they do not update Quest financial state. A wallet equal to the API's configured public `STREAMQUEST_VERIFIER_WALLET` must also match the finalized Anchor config's authorized verifier and that Quest's verifier. `POST .../verification/prepare` returns the exact `submit_verification(evidence_hash, success)` instruction. The verifier signs it in Wallet Standard; reconciliation checks the finalized signature, signer, config PDA, exact hash/result instruction, Quest PDA/mint/verifier, deadline and resulting account evidence hash/status. Only then does PostgreSQL project `verified_success` or `refundable`.

Ambiguous results become `manual_review`. The stream room exposes the private media preview and reasoned `SUCCESS`/`FAILURE` decision form only to an authenticated admin; the API enforces the same role and deadline. The authorized verifier still must sign and reconcile the Anchor instruction. If the deadline expires, any authenticated caller can prepare/reconcile permissionless `expire_quest`; PostgreSQL becomes `refundable` only after the finalized transaction and on-chain state agree. Contributors then use the Phase 1 individual claim path. A database review timeout alone never changes escrow state.

## Verification status and acceptance evidence

The evidence metadata/content routes are limited to the designated streamer, uploader and admin. Detailed OCR verification status/results are limited to the designated streamer, admin and configured verifier. `quest.evidence_submitted` and `quest.verification_status` are versioned public room events that contain only quest ID and status, never evidence details.

The real screenshot acceptance command is `python -X utf8 scripts/phase5_real_gta_fixture_acceptance.py` from `apps/api` (set `STREAMQUEST_TESSERACT_BINARY` when needed). With Tesseract `5.5.3.20260724`, it returned `SUCCESS` at position 1 for `oakesfresh` (80.10), `FAILURE` at position 2 for `bimbi2388` (69.18), and `MANUAL_REVIEW` for a wrong player, an in-race `POSITION 4/5` HUD without a result table, and a lower-resolution result screenshot (31.55 full-frame score). These are screenshots, not user-stream recordings, so they do not validate recording authenticity, stream continuity or anti-cheat state. The 55-point threshold remains provisional. The PostgreSQL duplicate-upload test and five screenshot upload-to-real-worker cases passed in the current 49-test WSL suite on isolated `streamquest_test`. Threshold review covered 15 original/derived-resolution OCR observations and 45 threshold evaluations; see the acceptance record. No independent original creator recording corpus or statistical calibration is claimed. Synthetic OCR images remain tool fixtures only.
