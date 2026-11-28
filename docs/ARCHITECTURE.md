# Architecture

The [master plan](../PROJECT_MASTER_PLAN.md) contains the canonical system diagram and product lifecycle. Financial authority is the Solana program; PostgreSQL owns stream sessions, votes, evidence metadata and job state. API/WebSocket events are projections and must reconcile after reconnect.

```mermaid
sequenceDiagram
  participant Viewer
  participant Web
  participant API
  participant Chain
  participant DB
  Viewer->>Web: Sign SQUSD funding transaction
  Web->>Chain: Submit to localnet/Devnet
  Chain-->>Web: Signature and finality
  Web->>API: Reconcile signature
  API->>Chain: Read finalized instruction and accounts
  API->>DB: Upsert contribution and quest projection
  API-->>Web: Funded state
```

Modules: `blockchain` contains the Phase 1 Anchor program and local tests; `apps/api` contains Phase 2/4 FastAPI auth, metadata, funding reconciliation, voting, events, migrations and tests; `apps/web` contains the Phase 3/4 Next.js room and Wallet Standard signer. Planned: `ai-engine` for bounded evidence processing and game adapters, and shared packages only where duplication warrants it. Create directories when their phase implements them.

Phase 1 uses the config-pinned coordinator as an on-chain signer for `select_quest` and `mark_refundable`. The quest PDA and deadlines are checked on-chain; the program does not store round or stream IDs. The Phase 4 API binds official selection to the closed round winner and enforces one active quest per stream. A malicious coordinator can still bypass the API and submit a different valid on-chain instruction. The streamer signs acceptance separately and token destinations remain fixed. Program timestamps gate deadlines; server timers are display/projection only. Reconciliation is idempotent and the UI distinguishes pending from finalized settlement.

Failures: an uncertain transaction is looked up before retry; RPC outages leave pending state; worker uncertainty enters review; review and verifier timeouts lead to a claimable path; a crashed round closer reruns idempotently under a database lock. Use UTC timestamps, monotonic elapsed measurements, structured event IDs and audit records.
