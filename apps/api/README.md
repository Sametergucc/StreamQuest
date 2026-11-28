# StreamQuest API — through Phase 7 release checks

FastAPI service for wallet login, stream/quest metadata, finalized SQUSD funding reconciliation, community voting, durable room events, quest actions, GTA V `RACE_WIN` evidence processing and signed payout/refund settlement. Run it with PostgreSQL; the code intentionally rejects SQLite.

Phase 6 settlement endpoints live in `app/settlement.py`. They prepare unsigned instructions and reconcile exact finalized SPL transfers with fixed recipients, integer fee arithmetic and on-chain contribution/refund state. Run `bash scripts/phase6_integration.sh` for the isolated six-scenario validator/API acceptance harness. See `../../docs/PHASE6_INTEGRATION.md`; no key material is written to its public report.

## Local setup (Ubuntu WSL2)

Use Python 3.14, PostgreSQL 18, and a dedicated local database/user. From this directory:

```bash
python3 -m venv .venv-linux
.venv-linux/bin/python -m pip install -r requirements.lock
# Install Tesseract OCR with English trained data, FFmpeg and FFprobe using the OS package manager.
createdb -h 127.0.0.1 -p 5432 -U streamquest streamquest
export STREAMQUEST_DATABASE_URL='postgresql+psycopg://streamquest:<local-password>@127.0.0.1:5432/streamquest'
export STREAMQUEST_REWARD_MINT='<actual-six-decimal-local-SQUSD-mint>'
export STREAMQUEST_SOLANA_RPC_URL='http://127.0.0.1:8899'
export STREAMQUEST_SOLANA_CLUSTER='localnet'
export STREAMQUEST_AUTH_DOMAIN='localhost'
export STREAMQUEST_COORDINATOR_WALLET='<public on-chain coordinator wallet>'
export STREAMQUEST_VERIFIER_WALLET='<public wallet authorized in the on-chain config>'
.venv-linux/bin/alembic upgrade head
.venv-linux/bin/uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
# In a second terminal, start the verification worker.
.venv-linux/bin/python -m app.verification_worker
```

`STREAMQUEST_PROGRAM_ID` defaults to the Phase 1 generated local program ID. Set it explicitly if you regenerate the deployment keypair. The coordinator setting is a public key only; the coordinator signs in the browser wallet and the API verifies the finalized transaction. `STREAMQUEST_COOKIE_SECURE=true` is required behind HTTPS; false is for local HTTP only. The test suite uses a synthetic valid public key as mint and mocked RPC responses for chain verification units; PostgreSQL tests use a separate disposable database and never send a chain transaction.

The verifier setting is also a public key only and must match both the finalized Anchor config and each Quest's verifier. The API never loads verifier private keys. Set `STREAMQUEST_EVIDENCE_STORAGE_DIR` to a private local directory; configure `STREAMQUEST_TESSERACT_BINARY`, `STREAMQUEST_TESSERACT_DATA_DIR`, `STREAMQUEST_OCR_LANGUAGE`, `STREAMQUEST_FFMPEG_BINARY` and `STREAMQUEST_FFPROBE_BINARY` when tool executables or English trained data are outside the default path. The worker caps uploads at 10 MiB for images, 50 MiB for video, 40 million image pixels, 120 seconds of video and 12 extracted frames. The current local filesystem storage is unencrypted at rest and is not a production object-store adapter.

The API allows credentialed browser requests from `http://localhost:3000` by default. Set `STREAMQUEST_WEB_ORIGIN` to the exact web origin when using another local host or port. Keep the origin explicit; the API does not enable credentialed wildcard CORS.

## Checks

```bash
# Use only the dedicated disposable test database; pytest truncates its tables.
export STREAMQUEST_DATABASE_URL='postgresql+psycopg://streamquest:<local-password>@127.0.0.1:5432/streamquest_test'
.venv-linux/bin/alembic downgrade base
.venv-linux/bin/alembic upgrade head
.venv-linux/bin/python -m pytest -q
.venv-linux/bin/ruff check app migrations tests
.venv-linux/bin/ruff format --check app migrations tests
```

The `test_api_postgres.py` tests truncate tables in the configured database. Use a disposable test database only. `test_chain.py` uses synthetic RPC data to check signer, instruction, mint, amount, PDA, vault, owner, rules hash, deadlines, finalized state and status projection. The runtime path performs actual `getTransaction` and `getAccountInfo` calls at `finalized` commitment.

Phase 4 adds one changeable vote per authenticated wallet and round. A stream owner or configured coordinator starts a round only after eligible quests' funding windows have closed. Round close is deadline checked, locked, deterministic and idempotent; room events are persisted with the state change. Clients reconnect using `since_version` and reload REST state. Community selection does not alter a quest's financial status: the coordinator must sign and reconcile `select_quest` for the winner and `mark_refundable` for each loser. Only a finalized on-chain selected winner can receive a streamer accept/reject action. The six-scenario Phase 6 flow and Phase 7 regression have passed against actual local-validator RPC.

Wallet auth verifies an Ed25519 signature over a domain, cluster, wallet, random nonce and expiry, then stores a hashed opaque session token server-side. New users start as `viewer`; streamer/admin role provisioning is a trusted operator action until an administrative workflow is built. The API never accepts a caller-supplied role or amount as proof of a chain transfer.

Phase 5 accepts raw image/video requests from the designated streamer, records private metadata and a global SHA-256, and queues one job per quest. Run one worker with `python -m app.verification_worker --once` for a single job or omit `--once` to poll. Clear OCR results remain off chain until the configured verifier wallet signs the prepared Anchor instruction and the API reconciles it at finalized commitment. Admin manual review is time bounded; after the on-chain verification deadline the permissionless `expire_quest` path can reconcile the quest to refundable. The standard API tests exercise chain reconciliation using synthetic finalized-RPC fixtures. A separate local smoke harness has also reconciled actual finalized Anchor verifier-success and expiry transactions through the API using disposable validator state and clearly labeled development-only evidence metadata; see `HANDOFF.md`. Tesseract/FFmpeg smoke checks use synthetic text imagery/video and validate tool invocation only. Current screenshot upload/worker/PostgreSQL and duplicate acceptance passed in the 49-test suite. The threshold review retains 55 provisionally for local development; production calibration and original-stream authenticity remain unverified. See `docs/PHASE5_ACCEPTANCE.md`. Run `bash scripts/phase5_acceptance_checks.sh` in the configured WSL environment for a fresh isolated test cluster.
