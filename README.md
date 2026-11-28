# StreamQuest

[Open the StreamQuest web demo](https://streamquest-discovery-llkzpvkso-sameterguccs-projects.vercel.app). The hosted preview includes the welcome page, game gallery, and Twitch discovery. The local stack supports StreamQuest rooms, voting, and test rewards.

Run locally in PowerShell 7 with `.\scripts\start-local.ps1`, then open [localhost:3000](http://localhost:3000). See [local runtime](docs/LOCAL_APP.md) for the actual configuration and service paths. The separate Devnet program, SQUSD and both settlement scenarios passed; see [actual Devnet results](docs/DEVNET_DEMO.md). Timed presentation and browser-extension signing remain unchecked.

**Don't just watch. Control the game.** A Solana creator-challenge prototype for GTA V, with off-chain voting and on-chain SQUSD test-token escrow.

**Current status:** Phases 0–6 are complete. Phase 7 local release checks passed (73 API tests, eight contract scenarios and six actual finalized chain/API scenarios). The local application is running, and actual Devnet deployment/mint/success/refunds passed independent finalized-RPC review. Phase 7 remains open for timed presentation and browser-extension acceptance. See [HANDOFF.md](HANDOFF.md), [Devnet evidence](docs/DEVNET_DEMO.md) and [security review](docs/PHASE7_SECURITY_REVIEW.md).

The user's earlier Devnet deferral ended after funding was reported and verified. Presentation preparation is complete: [spoken script, evidence and rehearsal plan](docs/PITCH.md). Timed rehearsal and browser-wallet walkthrough remain pending.

## Repository map

- `PROJECT_MASTER_PLAN.md`: single source of truth for product, architecture, milestones and acceptance.
- `docs/`: detailed product, contract, data, API, verification, design, security, testing and deployment specifications.
- `blockchain/`: Phase 1 Anchor program, local SQUSD tooling and validator integration tests. See [blockchain/README.md](blockchain/README.md).
- `apps/api/`: Phase 2, 4 and 5 FastAPI auth, metadata, finalized funding reconciliation, voting, events, quest actions, private evidence, OCR queue and verification reconciliation. See [apps/api/README.md](apps/api/README.md).
- `apps/web/`: Phase 3 and 4 responsive stream room, API-backed voting and wallet action flows. See [docs/FRONTEND_COMPONENTS.md](docs/FRONTEND_COMPONENTS.md) and [HANDOFF.md](HANDOFF.md) for current limitations.
- `TASKS.md`: prioritized checklist; `CHANGELOG.md`: completed changes; `AGENTS.md`: persistent instructions.
- `.env.example`: configuration contract without credentials.

Build and test commands are in the blockchain, API, and web package files. Actual screenshot/OCR acceptance, local settlement scenarios and public Devnet payout/refunds passed. Production OCR calibration, browser-extension acceptance and actual presentation remain distinct remaining work.
