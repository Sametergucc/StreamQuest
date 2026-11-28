# Running the local application

The local application was started and checked on 2026-11-27. It uses actual local-validator accounts, PostgreSQL metadata, signed wallet authentication and a real six-decimal SQUSD mint. The development stream is explicitly a draft with no live broadcast; no quests, votes or financial success were fabricated.

## Open and restart

Open the [welcome page](http://localhost:3000/) or the [game gallery](http://localhost:3000/enter). Choose a published GTA V broadcast to use funded race quests. Use the configured frontend origin `http://localhost:3000` for API access. API readiness is at [localhost:8001/ready](http://localhost:8001/ready). The local Solana RPC is `http://127.0.0.1:8899`.

From the repository root in PowerShell 7:

```powershell
.\scripts\start-local.ps1
```

The launcher starts hidden background processes and reuses responsive services. An occupied, unready port stops startup for inspection. The WSL backend supervisor owns its validator/API/worker and isolated PostgreSQL server; it preserves data on shutdown. No existing system database or old regression ledger is reset. The first temporary terminal-owned services stopped during a chat interruption; the background launcher was then run and readiness checked again.

| Service | Address/data |
| --- | --- |
| Next.js | `http://localhost:3000` |
| FastAPI | `http://localhost:8001` |
| Solana validator | `http://127.0.0.1:8899` |
| Dedicated PostgreSQL | `127.0.0.1:55448/streamquest_local_app` |
| Persistent WSL ledger/database/logs | `/home/erguc/.cache/streamquest/local-app/` |
| Ignored local runtime metadata | `blockchain/var/private-local/runtime.json` |
| Windows startup logs | `blockchain/var/private-local/*-output.log`, `*-errors.log` |

## Actual local configuration

- Program: `DVJ2q2uu2c6mDAsDnXhQC3NxJ6ixUxQPP4RbkbHgLg6r`.
- SQUSD mint: `EFRGTKBJTeehsxj85fSpL9TXHFSocHbR6GM5jqMcabzh`.
- Genesis: `AxRur8vCvpeUceHjJvRz76RpSU3noaEWn3wjQF5R6TZi`.
- Draft stream: `9f7eba3d-3895-4689-9859-dae57f14be9b`.
- Stream title: `Local development stream — no live broadcast`.
- Configured platform fee: zero. Historical release-test receipts used 250 basis points; do not substitute those old amounts into this live instance.

The trusted local development wallet serves as streamer, coordinator and verifier for this isolated setup. It is separate from Devnet signers. The backend never exposes its private key. A browser wallet is not automatically imported, funded or authenticated. Browser message/transaction signing remains a separate user-wallet check.

The local launcher enables streamer signup. In the gallery, connect and sign in with your browser wallet, then provide a Twitch channel or YouTube link to open the first room and activate streamer access. The server assigns this role to the authenticated wallet. The Devnet demo keeps its separately provisioned roles.

`bootstrap-local.ts` reuses the same saved mint/config and rejects a changed genesis or unexpected authority. `bootstrap_local_app.py` authenticates by a real signature, provisions only that authenticated local streamer, creates a draft through the API if absent, and preserves its ID on restart. It updates the public frontend configuration and retains the previous `.env.local` under the ignored local runtime directory. No fake gameplay/evidence/votes/transactions are seeded.

## Observed checks

- Frontend HTTP 200; API readiness returned `ready`; public blockchain config returned `localnet`.
- Real local mint/config initialization, signed authentication and draft stream creation succeeded. A subsequent background restart reused the same mint, genesis and stream.
- Browser showed `LOCALNET`, the actual draft stream title and `VOTING API CONNECTED` with an empty queue.
- Browser wallet selection modal opened and closed. A clean page after pinning/aliasing the wallet adapter recorded no error/warning messages during this check. No wallet extension or transaction signature was approved through that modal.
- Blockchain TypeScript/Prettier, helper Ruff/Python compilation and shell syntax passed. Frontend typecheck/lint passed after the wallet-context changes. This startup check does not rerun or replace the historical release suites.

The dependency graph still reports browser-irrelevant React Native peers and additional bs58/web3 peer-range warnings. The browser check covers the observed empty-wallet modal and room; it does not certify every adapter. See [security review](PHASE7_SECURITY_REVIEW.md) for the retained moderate npm findings.

## Isolated SOL reward checks

The [separate Devnet SOL preview](DEVNET_SOL.md) uses real test-network transactions with a dedicated local database and frontend port.

The regular launcher keeps its saved SQUSD mint. To exercise the SOL path, build the contract and run the dedicated harness in WSL from the repository root. It creates its own validator ledger and PostgreSQL database. Supply a new report path to preserve earlier acceptance results.

```bash
report_dir=$(mktemp -d /tmp/streamquest-sol-results-XXXXXX)
STREAMQUEST_TEST_NATIVE_SOL=1 STREAMQUEST_PHASE6_REPORT="$report_dir/report.json" \
  bash apps/api/scripts/phase6_integration.sh
```

The SOL mode uses the native mint `So11111111111111111111111111111111111111112`. Funding converts the exact lamport amount into wrapped SOL and commits it to escrow atomically. Payouts and refunds credit the recipient's wrapped SOL account. Its owner can unwrap the balance to SOL. [Wrapped SOL funding](https://solana.com/docs/tokens/basics/sync-native) · [Wrapped SOL redemption](https://solana.com/docs/tokens/basics/close-account)

For an independently authorized Devnet release, initialize the new program config with the native mint and migrate a separate database. Configure the API for Devnet with that program ID and mint, and configure its matching frontend for Devnet RPC. Verify the finalized program config before accepting any test quest. The saved Devnet SQUSD program and database retain their original reward asset.
