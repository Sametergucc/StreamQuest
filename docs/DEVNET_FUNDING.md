# Devnet deployment and continuation

**Status on 2026-11-27:** Funded, deployed, bootstrapped and both actual settlement scenarios passed. Independent finalized-RPC review matched both Quest states, zero liabilities/vaults and all three recipient deltas. The user resumed this work by funding the prepared payer. No mainnet assets or real USDC are used. See [actual Devnet results](DEVNET_DEMO.md).

## Verified public state

- Devnet genesis: `EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG`.
- Payer: `5Yi7NQRgRBoTRmU64zfKZfZrpJEZq1e57BD9qFKunYFA`. Funding was observed at 20,000,000,000 lamports; the post-bootstrap query returned 17,746,631,640. Later demo fees can change this balance. No further faucet funding is requested.
- Executable program: `GMQUTTZRxaHwJpcd252iHx3P9eeuXRntP8c2p8vrcNs1`.
- [Actual deployment transaction](https://explorer.solana.com/tx/2Kpj4Dc6qWHwJ1HPxu3rS66c8s5JYg7hQqj484Y5E8TNFkbkDtT2ZYb3GhkgeLNTU8prRuke8tsNaBNv76vamVND?cluster=devnet).
- Six-decimal SQUSD mint: `CU6VvcwJphoae69GjHiJZVk5APTK5qZosgvsd25RZXAp`; its finalized SPL mint account was independently checked as initialized.
- Artifact and deployed ProgramData: 391,312 program bytes, matching SHA-256 `ece35255c2b384cec0d19c58f41dac82de98d2b521b423c7a7331b783c3c48dc`.
- [Current readiness/account query](DEVNET_DEPLOYMENT.json), [actual bootstrap identities and signatures](DEVNET_BOOTSTRAP.json), [verified buffer recovery](DEVNET_UPLOAD_STATUS.json).

Private payer/program/actor keys and journals remain in ignored `blockchain/var/private-devnet/`. Do not print, commit, regenerate or import them into browser automation.

## What was recovered

The initial CLI upload left buffer `3sxF8XqEkqZ1ATx4vs3MWZMcuUNmm3XKKPwop7hHDmET` partially written under public RPC limits. Inspection verified its loader owner, authority, rent and bytes; no replacement buffer was created. Of 423 paced missing-chunk writes, 421 finalized and two expired unseen. Their expiry and remaining byte differences were inspected before submitting only the missing two chunks. The complete finalized buffer hash then matched the prepared artifact.

The one-attempt final deployment succeeded from that same buffer, and deployed ProgramData bytes were independently checked. The consumed buffer is now closed with zero lamports; this is expected after deployment. Preserve its key and audit journals. Do not rerun `deploy-devnet.sh`, the uploader or `finalize-devnet-deployment.sh` against this completed initial deployment. An existing attempt marker intentionally blocks blind retries.

The bootstrap subsequently created actual SQUSD/config/actors with a zero platform fee and bounded SDK backoff for 429 responses. The initial fresh-deploy budget was 4,478,280,080 lamports, including a conservative demo reserve; it is a preparation estimate, not a claim that all those lamports were spent.

## Current demo operation

The completed `blockchain/scripts/devnet-demo.sh` used a dedicated persistent local PostgreSQL database on port 55447 and a local API/real OCR worker on port 18077 against actual Devnet. Those temporary demo services stopped on exit with data preserved. The localnet browser at port 3000 remains running independently; see [local runtime](LOCAL_APP.md).

The demo provisions only the authenticated bootstrap streamer, uses real funding and sixty-second voting, and replays explicitly attributed historical screenshots. Replay-window timestamps are not original gameplay capture timestamps. The private `demo-journal.json` records known signatures before broadcast and prevents another funded run. Inspect existing processes, signatures and actual accounts before any recovery; never delete the journal to bypass its guard.

The driver wrote [DEVNET_DEMO_RESULTS.json](DEVNET_DEMO_RESULTS.json) after actual finalized payout, both individual failure refunds, empty vaults and matching API/on-chain terminal states. An [independent finalized-RPC audit](DEVNET_ACCEPTANCE.json) also passed. Observed timing includes polling/RPC delay and the documented stopped-payout recovery. Actual browser-extension signing, video recording and timed pitch remain unperformed.

## Read-only checks and later work

From the repository root in PowerShell:

```powershell
wsl.exe -d Ubuntu -- /mnt/c/Users/ERGUC/Documents/ChatGPT/StreamQuest/apps/api/.venv-linux/bin/python /mnt/c/Users/ERGUC/Documents/ChatGPT/StreamQuest/apps/api/scripts/devnet_readiness.py
wsl.exe -d Ubuntu -- /mnt/c/Users/ERGUC/Documents/ChatGPT/StreamQuest/apps/api/.venv-linux/bin/python /mnt/c/Users/ERGUC/Documents/ChatGPT/StreamQuest/apps/api/scripts/inspect_devnet_deployment.py
```

Review the completed demo and independent acceptance reports before presenting. Keep localnet and Devnet database/session stores and frontend environments separate; preserve completed journals instead of rerunning funded scenarios. The prepared three-minute script is a presentation plan, with longer underlying funding/voting/finality windows. See [actual receipts and timing](DEVNET_DEMO.md), [demo plan](DEMO_SCRIPT.md) and [pitch package](PITCH.md). Phase 7 remains open for manual acceptance.

## Historical funding blocker

Before the user's successful funding report, the payer was empty, the CLI faucet failed, meaningful PoW pools were empty, and the user encountered a GitHub faucet quota. The user deferred Devnet work, then resumed it by reporting funding. The independently listed faucet form was prepared without submitting OAuth on the user's behalf. No new accounts, rotating addresses, mainnet purchases or paid infrastructure were used. These earlier observations are historical, not current prerequisites. [Solana faucet guidance](https://solana.com/developers/cookbook/development/airdrops-and-faucets), [public RPC quota/backoff guidance](https://solana.com/developers/docs/references/clusters).
